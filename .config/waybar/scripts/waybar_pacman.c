#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <glib-unix.h>
#include <gtk/gtk.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static int listen_fd = -1;
static char sock_path[256];
static GHashTable *mod_states = NULL;

/* Progressive Waybar background clipping state (preserves window geometry & exclusive zone) */
static gboolean clip_active = FALSE;
static gboolean top_in_draw = FALSE;
static gboolean top_hooked = FALSE;
static double clip_left_x = 0.0;
static double clip_right_x = -1.0; /* >= 0 when restoring left-to-right */

typedef struct {
    GtkWidget *widget;
    gboolean active;
    gboolean hidden;
    gboolean in_draw;
    double tx;
    double ty;
    double sx;
    double sy;
    double rot;
} ModState;

static gboolean on_mod_draw(GtkWidget *w, cairo_t *cr, gpointer data) {
    ModState *st = (ModState *)data;
    if (!st || !st->active || st->in_draw)
        return FALSE;

    if (st->hidden || st->sx <= 0.01 || st->sy <= 0.01)
        return TRUE;

    GtkAllocation a;
    gtk_widget_get_allocation(w, &a);
    double cx = a.width * 0.5;
    double cy = a.height * 0.5;

    cairo_save(cr);
    cairo_translate(cr, cx + st->tx, cy + st->ty);
    cairo_rotate(cr, st->rot);
    cairo_scale(cr, st->sx, st->sy);
    cairo_translate(cr, -cx, -cy);

    st->in_draw = TRUE;
    gtk_widget_draw(w, cr);
    st->in_draw = FALSE;

    cairo_restore(cr);
    return TRUE;
}

static ModState *ensure_mod_state(GtkWidget *w) {
    if (!mod_states) {
        mod_states = g_hash_table_new_full(g_direct_hash, g_direct_equal, NULL, g_free);
    }
    ModState *st = (ModState *)g_hash_table_lookup(mod_states, w);
    if (!st) {
        st = g_new0(ModState, 1);
        st->widget = w;
        st->sx = 1.0;
        st->sy = 1.0;
        g_hash_table_insert(mod_states, w, st);
        g_signal_connect(w, "draw", G_CALLBACK(on_mod_draw), st);
    }
    return st;
}

static void collect_modules_cb(GtkWidget *w, gpointer data) {
    GPtrArray *arr = (GPtrArray *)data;
    if (!gtk_widget_get_visible(w) || !gtk_widget_get_realized(w))
        return;

    GtkStyleContext *sc = gtk_widget_get_style_context(w);
    gboolean is_mod_box = FALSE;
    if (sc) {
        if (gtk_style_context_has_class(sc, "modules-left") ||
            gtk_style_context_has_class(sc, "modules-center") ||
            gtk_style_context_has_class(sc, "modules-right")) {
            is_mod_box = TRUE;
        }
    }

    if (is_mod_box && GTK_IS_CONTAINER(w)) {
        GList *children = gtk_container_get_children(GTK_CONTAINER(w));
        for (GList *l = children; l != NULL; l = l->next) {
            GtkWidget *child = GTK_WIDGET(l->data);
            if (!gtk_widget_get_visible(child))
                continue;
            g_ptr_array_add(arr, child);
        }
        g_list_free(children);
        return;
    }

    if (GTK_IS_CONTAINER(w)) {
        gtk_container_forall(GTK_CONTAINER(w), collect_modules_cb, data);
    }
}

static gboolean on_top_draw(GtkWidget *w, cairo_t *cr, gpointer data) {
    (void)data;
    if (!clip_active || top_in_draw)
        return FALSE;

    GtkAllocation a;
    gtk_widget_get_allocation(w, &a);

    /* Clear entire bar surface to genuine transparency first */
    cairo_save(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
    cairo_set_source_rgba(cr, 0.0, 0.0, 0.0, 0.0);
    cairo_paint(cr);
    cairo_restore(cr);

    double x0 = clip_left_x;
    double x1 = (clip_right_x >= 0.0) ? clip_right_x : (double)a.width;
    if (x0 < 0.0) x0 = 0.0;
    if (x1 > (double)a.width) x1 = (double)a.width;
    if (x1 <= x0 + 0.5)
        return TRUE;

    cairo_save(cr);
    cairo_rectangle(cr, x0, 0.0, x1 - x0, (double)a.height);
    cairo_clip(cr);
    top_in_draw = TRUE;
    gtk_widget_draw(w, cr);
    top_in_draw = FALSE;
    cairo_restore(cr);
    return TRUE;
}

static GtkWidget *find_waybar_window(void) {
    GList *tops = gtk_window_list_toplevels();
    GtkWidget *found = NULL;
    for (GList *l = tops; l != NULL; l = l->next) {
        GtkWidget *w = GTK_WIDGET(l->data);
        if (gtk_widget_get_visible(w) && gtk_widget_get_realized(w)) {
            const char *name = gtk_widget_get_name(w);
            if (name && strstr(name, "waybar")) {
                found = w;
                break;
            }
            if (!found)
                found = w;
        }
    }
    g_list_free(tops);
    if (found && !top_hooked) {
        g_signal_connect(found, "draw", G_CALLBACK(on_top_draw), NULL);
        top_hooked = TRUE;
    }
    return found;
}

static GPtrArray *get_live_modules(GtkWidget **out_toplevel) {
    GtkWidget *top = find_waybar_window();
    if (out_toplevel)
        *out_toplevel = top;
    GPtrArray *arr = g_ptr_array_new();
    if (!top)
        return arr;
    gtk_container_forall(GTK_CONTAINER(top), collect_modules_cb, arr);
    return arr;
}

static GtkCssProvider *nobg_provider = NULL;

static void ensure_nobg_provider(void) {
    if (nobg_provider)
        return;
    nobg_provider = gtk_css_provider_new();
    const char *css =
        ".pacman-nobg {"
        "  background: transparent;"
        "  background-color: transparent;"
        "  background-image: none;"
        "  box-shadow: none;"
        "  border: none;"
        "}";
    gtk_css_provider_load_from_data(nobg_provider, css, -1, NULL);
    GdkScreen *screen = gdk_screen_get_default();
    if (screen) {
        gtk_style_context_add_provider_for_screen(
            screen,
            GTK_STYLE_PROVIDER(nobg_provider),
            GTK_STYLE_PROVIDER_PRIORITY_USER + 100
        );
    }
}

static void toggle_nobg_recursive(GtkWidget *w, gboolean add, gboolean skip_mpris) {
    if (skip_mpris) {
        const char *wname = gtk_widget_get_name(w);
        if (wname && strcmp(wname, "mpris") == 0)
            return;
        GtkStyleContext *wsc = gtk_widget_get_style_context(w);
        if (wsc && gtk_style_context_has_class(wsc, "modules-center"))
            return;
    }
    GtkStyleContext *sc = gtk_widget_get_style_context(w);
    if (sc) {
        if (add)
            gtk_style_context_add_class(sc, "pacman-nobg");
        else
            gtk_style_context_remove_class(sc, "pacman-nobg");
    }
    if (GTK_IS_CONTAINER(w)) {
        GList *children = gtk_container_get_children(GTK_CONTAINER(w));
        for (GList *l = children; l != NULL; l = l->next) {
            toggle_nobg_recursive(GTK_WIDGET(l->data), add, skip_mpris);
        }
        g_list_free(children);
    }
}

static gboolean bar_nobg_active = FALSE;

/* Render a single live GTK widget directly into an offscreen Cairo PNG (transparent background, no pill box) */
static gboolean capture_widget_png(GtkWidget *w, int idx) {
    GtkAllocation a;
    gtk_widget_get_allocation(w, &a);
    if (a.width <= 0 || a.height <= 0)
        return FALSE;

    ensure_nobg_provider();
    toggle_nobg_recursive(w, TRUE, FALSE);

    int scale = 2; /* Crisp HiDPI rendering on 1.2x scaled display */
    cairo_surface_t *surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, a.width * scale, a.height * scale);
    cairo_t *cr = cairo_create(surf);
    cairo_scale(cr, scale, scale);

    ModState *st = ensure_mod_state(w);
    gboolean prev_active = st->active;
    gboolean prev_hidden = st->hidden;
    st->active = FALSE;
    st->hidden = FALSE;
    st->in_draw = TRUE;
    gtk_widget_draw(w, cr);
    st->in_draw = FALSE;
    st->active = prev_active;
    st->hidden = prev_hidden;

    if (!bar_nobg_active) {
        toggle_nobg_recursive(w, FALSE, FALSE);
    } else {
        const char *wname = gtk_widget_get_name(w);
        if (wname && strcmp(wname, "mpris") == 0) {
            toggle_nobg_recursive(w, FALSE, FALSE);
        } else {
            GtkStyleContext *sc = gtk_widget_get_style_context(w);
            if (sc && gtk_style_context_has_class(sc, "modules-center"))
                toggle_nobg_recursive(w, FALSE, FALSE);
        }
    }

    char path[256];
    snprintf(path, sizeof(path), "%s/waybar-mod-%d.png", g_get_user_runtime_dir(), idx);
    cairo_status_t status = cairo_surface_write_to_png(surf, path);

    cairo_destroy(cr);
    cairo_surface_destroy(surf);
    return status == CAIRO_STATUS_SUCCESS;
}

static void handle_command(int client_fd, const char *cmd) {
    GtkWidget *top = NULL;
    GPtrArray *mods = get_live_modules(&top);

    if (strncmp(cmd, "QUERY", 5) == 0) {
        GString *resp = g_string_new("");
        if (top) {
            GtkAllocation talloc;
            gtk_widget_get_allocation(top, &talloc);
            g_string_append_printf(resp, "WIN %d %d\n", talloc.width, talloc.height);
            for (guint i = 0; i < mods->len; i++) {
                GtkWidget *w = GTK_WIDGET(g_ptr_array_index(mods, i));
                ensure_mod_state(w);
                GtkAllocation a;
                gtk_widget_get_allocation(w, &a);
                gint wx = 0, wy = 0;
                if (gtk_widget_translate_coordinates(w, top, 0, 0, &wx, &wy)) {
                    g_string_append_printf(resp, "MOD %u %d %d %d %d\n",
                                           i, wx, wy, a.width, a.height);
                }
            }
        }
        g_string_append(resp, "END\n");
        ssize_t ignored = write(client_fd, resp->str, resp->len);
        (void)ignored;
        g_string_free(resp, TRUE);
    } else if (strncmp(cmd, "CAPTURE ", 8) == 0) {
        int idx = atoi(cmd + 8);
        gboolean ok = FALSE;
        if (idx >= 0 && (guint)idx < mods->len) {
            GtkWidget *w = GTK_WIDGET(g_ptr_array_index(mods, (guint)idx));
            ok = capture_widget_png(w, idx);
        }
        const char *reply = ok ? "OK\n" : "ERR\n";
        ssize_t ignored = write(client_fd, reply, strlen(reply));
        (void)ignored;
    } else if (strncmp(cmd, "HIDE ", 5) == 0) {
        int idx = atoi(cmd + 5);
        if (idx >= 0 && (guint)idx < mods->len) {
            GtkWidget *w = GTK_WIDGET(g_ptr_array_index(mods, (guint)idx));
            ModState *st = ensure_mod_state(w);
            if (!st->hidden) {
                st->active = TRUE;
                st->hidden = TRUE;
                gtk_widget_queue_draw(w);
            }
        }
    } else if (strncmp(cmd, "SHOW ", 5) == 0) {
        int idx = atoi(cmd + 5);
        if (idx >= 0 && (guint)idx < mods->len) {
            GtkWidget *w = GTK_WIDGET(g_ptr_array_index(mods, (guint)idx));
            ModState *st = ensure_mod_state(w);
            st->active = FALSE;
            st->hidden = FALSE;
            gtk_widget_queue_draw(w);
        }
    } else if (strncmp(cmd, "SHOW_BG", 7) == 0) {
        clip_active = FALSE;
        clip_left_x = 0.0;
        clip_right_x = -1.0;
        if (top && bar_nobg_active) {
            toggle_nobg_recursive(top, FALSE, FALSE);
            bar_nobg_active = FALSE;
            gtk_widget_queue_draw(top);
        }
    } else if (strncmp(cmd, "POPIN ", 6) == 0) {
        double elapsed = atof(cmd + 6);
        for (guint i = 0; i < mods->len; i++) {
            GtkWidget *w = GTK_WIDGET(g_ptr_array_index(mods, i));
            ModState *st = ensure_mod_state(w);
            double delay = (double)i * 0.008;
            double t = elapsed - delay;
            if (t <= 0.0) {
                st->active = TRUE;
                st->hidden = TRUE;
            } else {
                double s = 1.0 - exp(-10.0 * t) * cos(20.0 * t);
                st->active = TRUE;
                st->hidden = FALSE;
                st->tx = 0.0;
                st->ty = -(1.0 - s) * 7.0;
                st->sx = fmax(0.02, s);
                st->sy = fmax(0.02, s);
                st->rot = (1.0 - s) * 0.08;
            }
            gtk_widget_queue_draw(w);
        }
    } else if (strncmp(cmd, "CLIP ", 5) == 0) {
        double x = atof(cmd + 5);
        clip_active = TRUE;
        clip_left_x = x;
        clip_right_x = -1.0;
        if (top)
            gtk_widget_queue_draw(top);
    } else if (strncmp(cmd, "NOBG_ALL", 8) == 0) {
        if (top) {
            ensure_nobg_provider();
            toggle_nobg_recursive(top, TRUE, TRUE);
            bar_nobg_active = TRUE;
            gtk_widget_queue_draw(top);
        }
    } else if (strncmp(cmd, "UNCLIP ", 7) == 0) {
        double right_w = atof(cmd + 7);
        clip_active = TRUE;
        clip_left_x = 0.0;
        clip_right_x = right_w;
        if (top)
            gtk_widget_queue_draw(top);
    } else if (strncmp(cmd, "RESTORE", 7) == 0) {
        clip_active = FALSE;
        clip_left_x = 0.0;
        clip_right_x = -1.0;
        if (top && bar_nobg_active) {
            toggle_nobg_recursive(top, FALSE, FALSE);
            bar_nobg_active = FALSE;
        }
        for (guint i = 0; i < mods->len; i++) {
            GtkWidget *w = GTK_WIDGET(g_ptr_array_index(mods, i));
            ModState *st = ensure_mod_state(w);
            st->active = FALSE;
            st->hidden = FALSE;
            st->tx = 0.0;
            st->ty = 0.0;
            st->sx = 1.0;
            st->sy = 1.0;
            st->rot = 0.0;
            gtk_widget_set_opacity(w, 1.0);
            gtk_widget_queue_draw(w);
        }
        if (top)
            gtk_widget_queue_draw(top);
    }

    g_ptr_array_free(mods, TRUE);
}

static gboolean on_client_io(gint fd, GIOCondition cond, gpointer data) {
    (void)data;
    if (cond & (G_IO_HUP | G_IO_ERR)) {
        close(fd);
        return G_SOURCE_REMOVE;
    }
    char buf[512];
    ssize_t n = read(fd, buf, sizeof(buf) - 1);
    if (n <= 0) {
        close(fd);
        return G_SOURCE_REMOVE;
    }
    buf[n] = '\0';
    char *saveptr = NULL;
    for (char *line = strtok_r(buf, "\n", &saveptr); line != NULL; line = strtok_r(NULL, "\n", &saveptr)) {
        handle_command(fd, line);
    }
    return G_SOURCE_CONTINUE;
}

static gboolean on_accept(gint fd, GIOCondition cond, gpointer data) {
    (void)cond;
    (void)data;
    int cfd = accept(fd, NULL, NULL);
    if (cfd >= 0) {
        fcntl(cfd, F_SETFL, O_NONBLOCK);
        g_unix_fd_add(cfd, G_IO_IN | G_IO_HUP | G_IO_ERR, on_client_io, NULL);
    }
    return G_SOURCE_CONTINUE;
}

G_MODULE_EXPORT void gtk_module_init(gint *argc, gchar ***argv) {
    (void)argc;
    (void)argv;

    char comm[64] = {0};
    FILE *cf = fopen("/proc/self/comm", "r");
    if (cf) {
        if (fgets(comm, sizeof(comm), cf)) {
            comm[strcspn(comm, "\r\n")] = '\0';
        }
        fclose(cf);
    }
    if (strcmp(comm, "waybar") != 0)
        return;

    g_unsetenv("GTK3_MODULES");

    const char *runtime = g_get_user_runtime_dir();
    snprintf(sock_path, sizeof(sock_path), "%s/waybar-pacman.sock", runtime);
    unlink(sock_path);

    listen_fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (listen_fd < 0)
        return;

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    strncpy(addr.sun_path, sock_path, sizeof(addr.sun_path) - 1);

    if (bind(listen_fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(listen_fd);
        listen_fd = -1;
        return;
    }
    chmod(sock_path, 0600);
    listen(listen_fd, 8);
    fcntl(listen_fd, F_SETFL, O_NONBLOCK);
    g_unix_fd_add(listen_fd, G_IO_IN, on_accept, NULL);
}

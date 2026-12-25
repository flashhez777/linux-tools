/* FLASH_THUNAR_EVENT_SOUND_MODULE_V1
 * User-scoped GTK 3 module: play the imported Windows navigation click when
 * Thunar activates a row/icon or a navigation control. It does not hook other
 * applications. The module is GPL-3.0-or-later.
 */
#include <gtk/gtk.h>
#include <gmodule.h>
#include <canberra.h>
#include <string.h>

static ca_context *flash_sound_context;
static gint64 flash_last_sound_us;

static gboolean
flash_is_thunar_process (void)
{
  const gchar *program = g_get_prgname ();
  gchar *basename;
  gboolean matches;

  if (program == NULL)
    return FALSE;

  basename = g_path_get_basename (program);
  matches = (g_ascii_strcasecmp (basename, "thunar") == 0);
  g_free (basename);
  return matches;
}

static void
flash_play_navigation_sound (void)
{
  const gchar *enabled;
  const gchar *theme;
  gint64 now;

  enabled = g_getenv ("FLASH_WINDOWS10_NAV_SOUNDS");
  if (enabled != NULL && (g_strcmp0 (enabled, "0") == 0 ||
                          g_ascii_strcasecmp (enabled, "false") == 0))
    return;

  now = g_get_monotonic_time ();
  if (now - flash_last_sound_us < 120000)
    return;
  flash_last_sound_us = now;

  if (flash_sound_context == NULL &&
      ca_context_create (&flash_sound_context) < 0)
    return;

  theme = g_getenv ("FLASH_WINDOWS10_SOUND_THEME");
  if (theme == NULL || *theme == '\0')
    theme = "FLASH-Windows10";

  /* Use a separate event from GTK's canberra-gtk-module button-pressed
   * hook. Otherwise the same toolbar click can produce two overlapping ticks.
   */
  ca_context_play (flash_sound_context, 0,
                   CA_PROP_EVENT_ID, "window-inactive-click",
                   CA_PROP_CANBERRA_XDG_THEME_NAME, theme,
                   CA_PROP_CANBERRA_XDG_THEME_OUTPUT_PROFILE, "stereo",
                   CA_PROP_MEDIA_ROLE, "event",
                   CA_PROP_EVENT_DESCRIPTION, "Thunar folder navigation",
                   NULL);
}

static gboolean
flash_on_activated (GSignalInvocationHint *hint,
                    guint                  n_param_values,
                    const GValue          *param_values,
                    gpointer               user_data)
{
  (void) hint;
  (void) n_param_values;
  (void) param_values;
  (void) user_data;

  flash_play_navigation_sound ();
  return TRUE;
}

G_MODULE_EXPORT void
gtk_module_init (gint *argc,
                 gchar ***argv)
{
  guint signal_id;

  (void) argc;
  (void) argv;

  if (!flash_is_thunar_process ())
    return;

  signal_id = g_signal_lookup ("row-activated", GTK_TYPE_TREE_VIEW);
  if (signal_id != 0)
    g_signal_add_emission_hook (signal_id, 0, flash_on_activated, NULL, NULL);

  signal_id = g_signal_lookup ("item-activated", GTK_TYPE_ICON_VIEW);
  if (signal_id != 0)
    g_signal_add_emission_hook (signal_id, 0, flash_on_activated, NULL, NULL);

  signal_id = g_signal_lookup ("clicked", GTK_TYPE_BUTTON);
  if (signal_id != 0)
    g_signal_add_emission_hook (signal_id, 0, flash_on_activated, NULL, NULL);

  signal_id = g_signal_lookup ("clicked", GTK_TYPE_TOOL_BUTTON);
  if (signal_id != 0)
    g_signal_add_emission_hook (signal_id, 0, flash_on_activated, NULL, NULL);

  signal_id = g_signal_lookup ("activate", GTK_TYPE_ENTRY);
  if (signal_id != 0)
    g_signal_add_emission_hook (signal_id, 0, flash_on_activated, NULL, NULL);
}

#ifndef FPSU_PATCH_DB_H
#define FPSU_PATCH_DB_H

#include "app.h"

#define FPSU_PATCH_SCRIPT_READY 0
#define FPSU_PATCH_NCL_ONLY 1
#define FPSU_PATCH_UNSAFE_ADDRESS (-2)

void patch_db_default_options(fpsu_game_result *result);
int patch_db_match_game(const fpsu_game *game, fpsu_game_result *result);
int patch_db_collect_game_options(const fpsu_game *game, fpsu_patch_option *options, int max_options);
int patch_db_collect_graphics_options(const fpsu_game *game, fpsu_patch_option *options, int max_options);
int patch_db_write_ncl(const fpsu_game *game, const fpsu_patch_option *option, char *out_path, size_t out_path_size);
int patch_db_remove_generated(const fpsu_game *game);
int patch_db_cleanup_runtime_artifacts(void);
int patch_db_validate_file(const char *path);
const char *patch_db_active_path(void);
int patch_db_is_native60(const fpsu_game *game);

/* Graphics patches that are on for a game (see patch_db.c). */
unsigned int patch_db_option_key(const fpsu_patch_option *option);
int patch_db_graphics_state_load(const fpsu_game *game, unsigned int *keys, int max_keys);
int patch_db_graphics_state_save(const fpsu_game *game, const unsigned int *keys, int count);
int patch_db_fps_record_save(const fpsu_game *game, const fpsu_patch_option *fps);
int patch_db_fps_record_load(const fpsu_game *game, fpsu_patch_option *fps);
int patch_db_fps_record_exists(const fpsu_game *game);
void patch_db_graphics_forget(const fpsu_game *game);
int patch_db_options_conflict(const fpsu_patch_option *a, const fpsu_patch_option *b);
/* FPS patch (or NULL) plus the graphics patches marked on, as one patch to write.
   Returns how many parts went in (0 = nothing to write), -1 when they do not fit. */
int patch_db_build_combined(const fpsu_patch_option *fps, const fpsu_patch_option *graphics,
    const unsigned char *on, int count, fpsu_patch_option *out);

#endif

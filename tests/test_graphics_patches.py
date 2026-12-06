import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USRDIR = ROOT / "release" / "USRDIR"

HARNESS = r'''
#include <stdio.h>
#include <sys/stat.h>
#include <dirent.h>
#ifdef _WIN32
#include <direct.h>
#include <io.h>
#define mkdir(path, mode) _mkdir(path)
#define fsync _commit
#endif
#include "patch_db.c"
int backup_path_is_safe_target(const char *path) { (void)path; return 0; }
int backup_copy_file(const char *id, const char *source, char *out, size_t size)
{ (void)id; (void)source; (void)out; (void)size; return -1; }
fpsu_lang i18n_detect_language(void) { return 0; }
const char *i18n_text(fpsu_lang lang, fpsu_text_id id) { (void)lang; (void)id; return ""; }

static fpsu_patch_option a, b, c, out, fps;
static void make(fpsu_patch_option *o, const char *label, const char *payload, int delay)
{
    memset(o, 0, sizeof(*o));
    o->method = FPSU_METHOD_NCL;
    o->status = FPSU_STATUS_KNOWN;
    snprintf(o->label, sizeof(o->label), "%s", label);
    snprintf(o->payload, sizeof(o->payload), "%s", payload);
    o->delay_seconds = delay;
}

int main(int argc, char **argv)
{
    fpsu_game game;
    memset(&game, 0, sizeof(game));
    snprintf(game.title_id, sizeof(game.title_id), "BLES01807");
    snprintf(game.version, sizeof(game.version), "01.27");
    snprintf(game.title, sizeof(game.title), "Grand Theft Auto V");
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "conflict")) {
        make(&a, "A", argv[2], 0);
        make(&b, "B", argv[3], 0);
        printf("%d", patch_db_options_conflict(&a, &b));
    } else if (!strcmp(argv[1], "gta")) {
        /* every pair of the real GTA V graphics options */
        static fpsu_patch_option list[64];
        int n = patch_db_collect_graphics_options(&game, list, 64), i, j;
        printf("%d", n);
        for (i = 0; i < n; ++i)
            for (j = i + 1; j < n; ++j)
                printf(" %d", patch_db_options_conflict(&list[i], &list[j]));
    } else if (!strcmp(argv[1], "list") && argc == 5) {
        static fpsu_patch_option found[192];
        int n;
        snprintf(game.title_id, sizeof(game.title_id), "%s", argv[2]);
        snprintf(game.version, sizeof(game.version), "%s", argv[3]);
        snprintf(game.title, sizeof(game.title), "%s", argv[4]);
        n = patch_db_collect_graphics_options(&game, found, 192);
        printf("%d %d %d", n, n ? (int)found[0].status : -1, patch_db_collect_graphics_options(&game, NULL, 0));
    } else if (!strcmp(argv[1], "keys")) {
        make(&a, "A", "0 00100000 01", 0);
        make(&b, "A", "0 00100000 02", 0);
        make(&c, "A", "0 00100000 01", 0);
        printf("%d %d %d", patch_db_option_key(&a) != patch_db_option_key(&b),
            patch_db_option_key(&a) == patch_db_option_key(&c), patch_db_option_key(&a) != 0);
    } else if (!strcmp(argv[1], "state")) {
        unsigned int keys[4] = {0x11u, 0xdeadbeefu, 0x7u}, back[4];
        int n;
        printf("%d", patch_db_graphics_state_save(&game, keys, 3));
        n = patch_db_graphics_state_load(&game, back, 4);
        printf(" %d %x %x %x", n, back[0], back[1], back[2]);
        patch_db_graphics_state_save(&game, keys, 0);
        printf(" %d", patch_db_graphics_state_load(&game, back, 4));
    } else if (!strcmp(argv[1], "fps")) {
        make(&fps, "60 FPS", "0 004A0E34 4800006C;0 01F891B4 00000001", 120);
        int r;
        printf("%d", patch_db_fps_record_exists(&game));
        printf(" %d", patch_db_fps_record_save(&game, &fps));
        memset(&out, 0, sizeof(out));
        printf(" %d", patch_db_fps_record_exists(&game));
        r = patch_db_fps_record_load(&game, &out);
        printf(" %d %s|", r, out.payload);
        patch_db_graphics_forget(&game);
        printf("%d", patch_db_fps_record_exists(&game));
        printf(" %d", patch_db_fps_record_load(&game, &out));
    } else if (!strcmp(argv[1], "combine")) {
        static fpsu_patch_option list[3];
        unsigned char on[3] = {1, 0, 1};
        int parts;
        make(&fps, "60 FPS", "0 004A0E34 4800006C", 120);
        make(&list[0], "G1", "0 00200000 01", 150);
        make(&list[1], "G2", "0 00300000 02", 10);
        make(&list[2], "G3", "0 00400000 03", 30);
        parts = patch_db_build_combined(&fps, list, on, 3, &out);
        printf("%d|%s|%d|%s|", parts, out.payload, out.delay_seconds, out.label);
        parts = patch_db_build_combined(NULL, list, on, 3, &out);
        printf("%d|%s|%d|", parts, out.payload, out.delay_seconds);
        on[0] = on[2] = 0;
        printf("%d|", patch_db_build_combined(NULL, list, on, 3, &out));
        printf("%d|%s", patch_db_build_combined(&fps, list, on, 3, &out), out.payload);
    } else if (!strcmp(argv[1], "toolong")) {
        static fpsu_patch_option list[3];
        unsigned char on[3] = {1, 1, 1};
        int i;
        for (i = 0; i < 3; ++i) {
            make(&list[i], "big", "", 0);
            memset(list[i].payload, 'A', 3000);
            list[i].payload[3000] = 0;
        }
        printf("%d", patch_db_build_combined(NULL, list, on, 3, &out));
    } else {
        return 1;
    }
    return 0;
}
'''


class GraphicsPatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("cc") or shutil.which("gcc")
        if not compiler:
            raise unittest.SkipTest("Host C compiler required")
        cls.work = tempfile.TemporaryDirectory()
        work = Path(cls.work.name)
        bundled = work / "bundled"
        data = work / "data"
        bundled.mkdir()
        data.mkdir()
        for name in ("patches.csv", "graphics_patches.csv", "fix_patches.csv", "pre_patches.csv", "native60.csv"):
            shutil.copy(USRDIR / name, bundled / name)
        (work / "graphics.c").write_text(HARNESS, encoding="utf-8")
        cls.binary = work / "graphics"
        subprocess.run(
            [compiler, "-std=gnu99", "-ffunction-sections", "-Wl,--gc-sections",
             "-I", str(ROOT / "include"), "-I", str(ROOT / "source"),
             f'-DFPSU_APP_USRDIR="{bundled.as_posix()}"', f'-DFPSU_DATA_ROOT="{data.as_posix()}"',
             str(work / "graphics.c"), "-o", str(cls.binary)],
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def run_tool(self, *args):
        return subprocess.check_output([str(self.binary), *args], text=True)

    def test_overlapping_writes_conflict(self):
        self.assertEqual(self.run_tool("conflict", "0 00100000 01020304", "0 00100002 AA"), "1")
        self.assertEqual(self.run_tool("conflict", "0 00100000 01;0 00200000 02", "0 00200000 FF"), "1")

    def test_separate_or_adjacent_writes_do_not_conflict(self):
        self.assertEqual(self.run_tool("conflict", "0 00100000 01020304", "0 00100004 AA"), "0")
        self.assertEqual(self.run_tool("conflict", "0 00100000 01", "0 00300000 02"), "0")

    def test_real_gta_v_variants_conflict_with_each_other(self):
        # Levels of one setting (Population 25%/50%, Draw Distance 25%/50%) write the same
        # address; different settings (Draw Distance and Shadow Distance) do not.
        count, *pairs = self.run_tool("gta").split()
        count = int(count)
        self.assertEqual(count, 29)

        def conflict(i, j):
            return pairs[sum(count - 1 - k for k in range(i)) + (j - i - 1)]

        self.assertEqual(conflict(0, 1), "1")   # Population 25% / 50%
        self.assertEqual(conflict(8, 10), "1")  # Draw Distance 25% / 50%
        self.assertEqual(conflict(8, 17), "0")  # Draw Distance 25% / Shadow Distance 25%

    def test_other_title_id_of_the_same_game_gets_the_graphics_patches(self):
        # Blur from another region / digital release: the BLES00759 rows, applied as they are
        # (status from the database, not "other version").
        self.assertEqual(self.run_tool("list", "BLES00759", "01.00", "Blur"), "33 2 33")
        self.assertEqual(self.run_tool("list", "BLUS30295", "01.00", "Blur"), "33 2 33")
        self.assertEqual(self.run_tool("list", "NPEB01283", "01.27", "Grand Theft Auto V"), "29 2 29")
        self.assertEqual(self.run_tool("list", "BLUS99999", "01.00", "Jogo Sem Patch"), "0 -1 0")
        # 68 options (Multiplayer + Zombies): above the old limit of 64, inside FPSU_MAX_GRAPHICS_CHOICES.
        self.assertEqual(self.run_tool("list", "BLES02166", "01.07", "Call of Duty: Black Ops III"), "68 2 68")
        # 131 options: above the old limit of 96.
        self.assertEqual(self.run_tool("list", "BLES01649", "01.04", "Crysis 3"), "131 2 131")

    def test_no_game_has_more_graphics_options_than_the_app_shows(self):
        import re
        limit = int(re.search(r"#define FPSU_MAX_GRAPHICS_CHOICES (\d+)",
                              (ROOT / "source" / "main.c").read_text(encoding="utf-8", errors="ignore")).group(1))
        counts = {}
        for line in (USRDIR / "graphics_patches.csv").read_text(encoding="utf-8-sig").splitlines():
            if not line or line.startswith("#"):
                continue
            key = tuple(line.split("|")[:2])
            counts[key] = counts.get(key, 0) + 1
        self.assertLessEqual(max(counts.values()), limit, max(counts, key=counts.get))

    def test_patch_key_identifies_label_and_code(self):
        self.assertEqual(self.run_tool("keys"), "1 1 1")

    def test_state_is_saved_loaded_and_cleared(self):
        self.assertEqual(self.run_tool("state"), "0 3 11 deadbeef 7 0")

    def test_fps_record_round_trip_and_forget(self):
        self.assertEqual(self.run_tool("fps"),
                         "0 0 1 0 0 004A0E34 4800006C;0 01F891B4 00000001|0 -1")

    def test_combined_patch_joins_fps_and_graphics_that_are_on(self):
        out = self.run_tool("combine").split("|")
        self.assertEqual(out[0:4], ["3", "0 004A0E34 4800006C;0 00200000 01;0 00400000 03", "150",
                                    "FPS + 2 grafico(s)"])
        self.assertEqual(out[4:7], ["2", "0 00200000 01;0 00400000 03", "150"])
        self.assertEqual(out[7], "0")
        self.assertEqual(out[8:10], ["1", "0 004A0E34 4800006C"])

    def test_patches_that_do_not_fit_are_refused(self):
        self.assertEqual(self.run_tool("toolong"), "-1")


if __name__ == "__main__":
    unittest.main()

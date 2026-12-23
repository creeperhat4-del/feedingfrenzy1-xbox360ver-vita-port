// dxtenc <w> <h> <1|5>: RGBA8 rows (w*h*4 bytes) on stdin -> BC1 (DXT1) or BC3 (DXT5) blocks on stdout, high quality.
// PC tool for the Vita's small texture pack (port/tools/ff1_small_files.py). Uses stb_dxt.h (public domain,
// v1.12, nothings/stb commit 31c1ad37, fetched by build.sh); w and h must be multiples of 4.
#include <string.h>
#define STB_DXT_IMPLEMENTATION
#include "stb_dxt.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
  if (argc != 4) return 2;
  int w = atoi(argv[1]), h = atoi(argv[2]), kind = atoi(argv[3]);
  if (w <= 0 || h <= 0 || (w & 3) || (h & 3) || (kind != 1 && kind != 5)) return 2;
  size_t n = (size_t)w * h * 4;
  unsigned char *in = malloc(n);
  if (!in || fread(in, 1, n, stdin) != n) return 3;
  unsigned char block[64], out[16];
  for (int by = 0; by < h; by += 4)
    for (int bx = 0; bx < w; bx += 4) {
      for (int y = 0; y < 4; ++y)
        for (int x = 0; x < 16; ++x) block[y * 16 + x] = in[((size_t)(by + y) * w + bx) * 4 + x];
      stb_compress_dxt_block(out, block, kind == 5, STB_DXT_HIGHQUAL);
      fwrite(out, 1, kind == 5 ? 16 : 8, stdout);
    }
  return 0;
}

#include <ft2build.h>
#include FT_FREETYPE_H
#include FT_GLYPH_H

int observe(int x, int k, int out[4]) {
    FT_Vector v = {x, k};
    FT_Matrix m = {2L * 65536, 65536, 0, 3L * 65536};
    FT_Vector_Transform(&v, &m);
    out[0] = (int)v.x;
    out[1] = (int)v.y;
    out[2] = (int)FT_MulDiv(k, 6, 2);
    out[3] = (int)FT_MulDiv(x, 6, 2);
    return 0;
}

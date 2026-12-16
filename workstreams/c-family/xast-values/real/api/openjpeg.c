#include <openjpeg.h>

int observe(int x, int k, int out[4]) {
    opj_image_cmptparm_t p = {0};
    p.dx = p.dy = 1;
    p.w = (OPJ_UINT32)(x + 1);
    p.h = (OPJ_UINT32)(k + 1);
    p.prec = 8;
    opj_image_t *img = opj_image_create(1, &p, OPJ_CLRSPC_GRAY);
    if (!img)
        return 1;
    opj_image_comp_t *gray = &img->comps[0];
    if (!gray->data || gray->w != p.w || gray->h != p.h) {
        opj_image_destroy(img);
        return 2;
    }
    out[0] = (int)gray->w;
    out[1] = (int)gray->h;
    OPJ_UINT32 last = gray->w * gray->h - 1;
    gray->data[last] = x + k;
    out[2] = (int)gray->prec;
    out[3] = (int)img->comps[0].data[last];
    opj_image_destroy(img);
    return 0;
}

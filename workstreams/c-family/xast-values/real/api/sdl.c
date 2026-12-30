#include <SDL3/SDL_rect.h>

int observe(int x, int k, int out[4]) {
    SDL_Rect a = {0, 0, x + 1, k + 1}, b = {0, 0, 8, 8}, result;
    if (!SDL_GetRectIntersection(&a, &b, &result))
        return 1;
    out[0] = result.h;
    out[1] = result.w;
    SDL_Rect c = {x + 1, k + 1, 1, 1};
    if (!SDL_GetRectUnion(&a, &c, &result))
        return 2;
    out[2] = result.w;
    out[3] = result.h;
    return 0;
}

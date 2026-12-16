#include <box2d/collision.h>
#include <math.h>

int observe(int x, int k, int out[4]) {
    b2Polygon box = b2MakeBox((float)(x + 1), (float)(k + 1));
    b2AABB bounds = b2ComputePolygonAABB(&box, b2Transform_identity);
    b2MassData mass = b2ComputePolygonMass(&box, 1.0f);
    out[0] = (int)lroundf(bounds.upperBound.x);
    out[1] = (int)lroundf(bounds.upperBound.y);
    out[2] = (int)lroundf(mass.mass);
    out[3] = (int)lroundf(mass.center.x);
    return 0;
}

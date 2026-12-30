struct Adapter {}; int& operator*(Adapter); int input();
template<class Iter> void write(Iter it) {
    *it++ = input();
}

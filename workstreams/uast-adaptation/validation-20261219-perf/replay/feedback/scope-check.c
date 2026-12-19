#define COUNT(x) ((x) + (x))
#define TAKE(f, arg) f(arg)
int consume(int);
int compute(int value) {
    int acc = COUNT(value);
    {
        int value = acc + 1;
        TAKE(consume,
             acc); acc += value;
    }
    return value + acc;
}

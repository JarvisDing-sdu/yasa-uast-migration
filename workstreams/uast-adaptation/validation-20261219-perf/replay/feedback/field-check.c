struct First { int key; };
struct Second { int key; };
struct Outer { struct First a; struct Second b; };
int use(struct Outer *p, struct First value) {
  return p->a.key + p->a.key + p->b.key + value.key;
}

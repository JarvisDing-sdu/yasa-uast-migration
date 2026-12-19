struct Token { int payload; };
struct Copy {
    int payload;
    Copy(int n): payload(n) {}
    Copy(const Copy& other): payload(other.payload + 1) {}
};
int by_value(int n) { try { throw Token{n}; } catch (Token t) { return t.payload; } }
int by_ref(int n) { try { throw Token{n}; } catch (const Token& t) { return t.payload; } }
int explicit_copy(int n) { try { throw Copy(n); } catch (Copy e) { return e.payload; } }
int by_scalar(int n) { try { throw n; } catch (int i) { return i; } }
int blank(int n) { try { throw Copy(n); } catch (Copy) { return 0; } }
int other(int n) { try { throw n; } catch (...) { return -1; } }

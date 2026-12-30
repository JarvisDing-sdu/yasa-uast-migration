// Read Clang's JSON stream. Report the spelling of explicit, named functions
// whose direct CompoundStmt has ordinary braces in a project file.
#include <rapidjson/reader.h>
#include <rapidjson/filereadstream.h>
#include <cstdio>
#include <iostream>
#include <set>
#include <string>
#include <tuple>
#include <vector>

using std::string;
struct Endpoint {
    string file;
    int64_t offset = -1;
    bool macro = false;
};
struct Item {
    string key, role, kind, name;
    bool node = false, skip = false;
    Endpoint start, end;
};
struct HeaderBodies : rapidjson::BaseReaderHandler<rapidjson::UTF8<>, HeaderBodies> {
    string root, current;
    std::vector<Item> stack;
    std::set<std::tuple<string, int64_t, int64_t, string>> rows;
    bool complete = false;
    explicit HeaderBodies(const char* value) : root(string(value) + "/") { stack.reserve(192); }

    bool Key(const char* v, rapidjson::SizeType n, bool) {
        stack.back().key.assign(v,n);
        return true;
    }
    bool StartObject() {
        Item frame;
        if (stack.empty()) frame.node = true;
        else {
            const auto& parent = stack.back();
            frame.role = parent.key;
            frame.node = parent.node && parent.key == "inner";
            frame.skip = parent.skip;
        }
        stack.emplace_back(std::move(frame));
        return true;
    }
    static bool position(const string& k) {
        return k=="loc" || k=="begin" || k=="end" || k=="spellingLoc" || k=="expansionLoc";
    }
    bool String(const char* s,rapidjson::SizeType n,bool) {
        if (stack.empty()) return true;
        auto& item = stack.back();
        if (item.key=="file" && position(item.role)) current.assign(s,n);
        else if (item.key=="kind") item.kind.assign(s,n);
        else if (item.key=="name") item.name.assign(s,n);
        return true;
    }
    bool Bool(bool v) {
        auto& item = stack.back();
        if (item.key=="isImplicit" && v) item.skip = true;
        return true;
    }
    bool Uint(unsigned n) {return Uint64(n);}
    bool Uint64(uint64_t n) {
        if (stack.back().key=="offset") stack.back().start.offset=n;
        return true;
    }
    static bool function(const string& k) {
        return k=="FunctionDecl" || k=="CXXMethodDecl" || k=="CXXConstructorDecl" ||
               k=="CXXDestructorDecl" || k=="CXXConversionDecl";
    }
    bool EndObject(rapidjson::SizeType) {
        auto& v = stack.back();
        if (v.role=="begin" || v.role=="end") v.start.file=current;
        if (stack.size()==1) complete = v.kind=="TranslationUnitDecl";
        else {
            auto& p=stack[stack.size()-2];
            if (v.role=="begin") p.start=std::move(v.start);
            else if (v.role=="end") p.end=std::move(v.start);
            else if (v.role=="range") {p.start=std::move(v.start); p.end=std::move(v.end);}
            else if (v.role=="spellingLoc" || v.role=="expansionLoc") p.start.macro=true;
            if (v.node && !v.skip && v.kind=="CompoundStmt" && function(p.kind) && !p.name.empty() &&
                !v.start.macro && !v.end.macro && v.start.offset>=0 && v.end.offset>v.start.offset &&
                v.start.file==v.end.file && v.start.file.compare(0,root.size(),root)==0)
                rows.emplace(v.start.file,v.start.offset,v.end.offset,p.name);
        }
        stack.pop_back();
        return true;
    }
};

int main(int argc,char** argv) {
    if (argc!=2) return 2;
    HeaderBodies bodies(argv[1]);
    char buf[65536];
    rapidjson::FileReadStream stream(stdin,buf,sizeof buf);
    rapidjson::Reader reader;
    if (!reader.Parse(stream,bodies) || !bodies.complete || !bodies.stack.empty()) return 1;
    for (const auto& [file,open,close,name]:bodies.rows) {
        if (file.find_first_of("\t\r\n")!=string::npos || name.find_first_of("\t\r\n")!=string::npos) return 3;
        std::cout << file << '\t' << open << '\t' << close << '\t' << name << '\n';
    }
    return 0;
}

// 准确度->数值与标准库->纯词法路径操作

#include <filesystem>
#include <string>
namespace fs = std::filesystem;

// 拼接后的末段和上级目录各自取值
int cx_path_join_a(int x, int k) {
    auto p = fs::path(std::to_string(k)) / std::to_string(x);
    return int(p.parent_path().string().front());
}

int cx_path_join_b(int x, int k) {
    auto p = fs::path(std::to_string(k)) / std::to_string(x);
    return int(p.filename().string().front());
}

// 词法归一化消去上一级目录
int cx_path_normal_a(int x, int k) {
    auto p = fs::path(std::to_string(k)) / std::to_string(x) / "..";
    auto normalized = p.lexically_normal();
    return int(normalized.parent_path().filename().string().front());
}

int cx_path_normal_b(int x, int k) {
    auto p = fs::path(std::to_string(k)) / std::to_string(x) / "..";
    auto normalized = p.lexically_normal();
    return int(p.parent_path().filename().string().front());
}

// 文件名主体与扩展名的分离
int cx_path_ext_a(int x, int k) {
    fs::path p(std::to_string(x) + "." + std::to_string(k));
    return int(p.extension().string().back());
}

int cx_path_ext_b(int x, int k) {
    fs::path p(std::to_string(x) + "." + std::to_string(k));
    return int(p.stem().string().front());
}

// 副本替换文件名后与原路径隔离
int cx_path_replace_a(int x, int k) {
    fs::path a(std::to_string(x));
    auto b = a;
    b.replace_filename(std::to_string(k));
    return int(b.string().front());
}

int cx_path_replace_b(int x, int k) {
    fs::path a(std::to_string(x));
    auto b = a;
    b.replace_filename(std::to_string(k));
    return int(a.string().front());
}

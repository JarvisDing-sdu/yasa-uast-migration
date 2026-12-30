#include <spdlog/logger.h>
#include <spdlog/sinks/ostream_sink.h>
#include <sstream>

int observe(int x, int k, int out[4]) {
    std::ostringstream stream;
    auto dest = std::make_shared<spdlog::sinks::ostream_sink_mt>(stream);
    spdlog::logger writer("numeric", dest);
    writer.set_pattern("%v");
    writer.info("{}:{}", x, k);
    auto text = stream.str();
    if (text.size() < 3)
        return 1;
    out[0] = text.at(2) - '0';
    out[1] = text.at(0) - '0';
    writer.set_level(spdlog::level::info);
    out[2] = writer.should_log(static_cast<spdlog::level::level_enum>(x));
    out[3] = writer.should_log(static_cast<spdlog::level::level_enum>(k));
    return 0;
}

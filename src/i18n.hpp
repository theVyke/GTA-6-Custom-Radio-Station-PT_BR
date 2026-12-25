// i18n.hpp  --  immutable session locale catalog with English fallback, named parameters and plural variants.
#pragma once

#include "json_lite.hpp"
#include <algorithm>
#include <cctype>
#include <cstdarg>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <initializer_list>
#include <map>
#include <mutex>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace fm::i18n {

using LogFn = void (*)(const char* fmt, ...);

struct Param {
    std::string_view name;
    std::string_view value;
};

namespace detail {

inline std::string trim_ascii(std::string_view s)
{
    const auto a = s.find_first_not_of(" \t\r\n");
    if (a == std::string_view::npos) return {};
    const auto b = s.find_last_not_of(" \t\r\n");
    return std::string(s.substr(a, b - a + 1));
}

inline std::string lower_ascii(std::string_view s)
{
    std::string out(s);
    for (char& c : out)
        if (c >= 'A' && c <= 'Z') c = char(c - 'A' + 'a');
    return out;
}

inline bool valid_key_name(std::string_view k)
{
    if (k.empty() || k.size() > 160) return false;
    for (unsigned char c : k) {
        const bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                        (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-';
        if (!ok) return false;
    }
    return true;
}

inline bool valid_entry_text(std::string_view v, const char*& reason)
{
    if (v.empty()) { reason = "empty string"; return false; }
    if (v.find_first_not_of(" \t\r\n") == std::string_view::npos) { reason = "whitespace-only string"; return false; }
    if (!fm::json::valid_utf8(v.data(), v.size())) { reason = "invalid UTF-8 or embedded NUL"; return false; }
    for (unsigned char c : v) {
        if ((c < 0x20 && c != '\n' && c != '\t') || c == 0x7F) {
            reason = "disallowed control character";
            return false;
        }
    }
    return true;
}

// Extracts {param} tokens (`[a-z0-9_]+`). Returns false if braces are unbalanced or malformed.
inline bool extract_placeholders(std::string_view text, std::vector<std::string>& out)
{
    out.clear();
    for (size_t i = 0; i < text.size(); ++i) {
        if (text[i] == '{') {
            const size_t close = text.find('}', i + 1);
            if (close == std::string_view::npos || close == i + 1) return false;
            const std::string_view token = text.substr(i + 1, close - i - 1);
            for (unsigned char c : token) {
                if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
            }
            std::string name(token);
            if (std::find(out.begin(), out.end(), name) == out.end()) out.push_back(std::move(name));
            i = close;
        } else if (text[i] == '}') {
            return false;
        }
    }
    std::sort(out.begin(), out.end());
    return true;
}

inline bool placeholders_match(std::string_view candidate, std::string_view reference_en)
{
    std::vector<std::string> a, b;
    if (!extract_placeholders(candidate, a)) return false;
    if (!extract_placeholders(reference_en, b)) return a.empty();
    return a == b;
}

struct State {
    mutable std::mutex mu;
    std::string language = "en";
    bool active = false;            // true when a non-English catalog is active
    bool locked = false;            // immutable after startup in game sessions
    LogFn logger = nullptr;
    std::unordered_map<std::string, std::string> entries;
    mutable std::unordered_set<std::string> warned;
    mutable size_t missing_count = 0;
    mutable size_t diag_count = 0;
    // Persistent storage for C-string pointers handed to long-lived C/VISE interfaces.
    std::string pause_row_buf = "Custom Radio Settings";
    std::string pause_title_buf = "CUSTOM RADIO SETTINGS";
    std::string pause_exit_buf = "Exit Game";

    void diag_once_locked(const std::string& tag, const char* fmt, ...) const
    {
        if (!warned.insert(tag).second) return;
        const bool is_miss = tag.rfind("miss:", 0) == 0;
        if (is_miss) {
            ++missing_count;
            if (missing_count > 16) {
                if (missing_count == 17 && logger) {
                    ++diag_count;
                    logger("i18n: locale %s has more missing keys; further missing-key notices suppressed",
                           language.c_str());
                }
                return;
            }
        }
        ++diag_count;
        if (!logger) return;
        char buf[384];
        va_list ap;
        va_start(ap, fmt);
        std::vsnprintf(buf, sizeof(buf), fmt, ap);
        va_end(ap);
        logger("%s", buf);
    }
};

inline State& state()
{
    static State s;
    return s;
}

inline bool parse_catalog_json(std::string_view raw,
                               std::unordered_map<std::string, std::string>& out_map,
                               const State& st,
                               std::string_view locale_code,
                               std::string& file_error)
{
    out_map.clear();
    if (raw.size() >= 2) {
        const unsigned char b0 = static_cast<unsigned char>(raw[0]);
        const unsigned char b1 = static_cast<unsigned char>(raw[1]);
        if ((b0 == 0xFF && b1 == 0xFE) || (b0 == 0xFE && b1 == 0xFF)) {
            file_error = "UTF-16 encoding unsupported";
            return false;
        }
    }
    if (raw.size() >= 3 &&
        static_cast<unsigned char>(raw[0]) == 0xEF &&
        static_cast<unsigned char>(raw[1]) == 0xBB &&
        static_cast<unsigned char>(raw[2]) == 0xBF) {
        raw.remove_prefix(3);
    }
    if (!fm::json::valid_utf8(raw.data(), raw.size())) {
        file_error = "invalid UTF-8 or embedded NUL";
        return false;
    }
    fm::json::Json root;
    fm::json::JsonParser ps{raw.data(), raw.data() + raw.size(), 0, true};
    if (!ps.value(root)) {
        file_error = "malformed JSON syntax";
        return false;
    }
    ps.ws();
    if (ps.p != ps.e) {
        file_error = "trailing data after root JSON value";
        return false;
    }
    if (root.kind != fm::json::Json::Obj) {
        file_error = "root JSON value is not an object";
        return false;
    }
    std::unordered_set<std::string> seen_keys;
    seen_keys.reserve(root.obj_keys.size());
    for (const auto& k : root.obj_keys) {
        if (!seen_keys.insert(k).second) {
            file_error = "duplicate key '" + k + "'";
            return false;
        }
    }
    out_map.reserve(root.obj_keys.size());
    for (size_t i = 0; i < root.obj_keys.size(); ++i) {
        const std::string& k = root.obj_keys[i];
        const fm::json::Json& v = root.obj_vals[i];
        if (!valid_key_name(k)) {
            st.diag_once_locked("badkey:" + k, "i18n: locale %.*s key '%s' rejected (invalid key name); using English fallback",
                                int(locale_code.size()), locale_code.data(), k.c_str());
            continue;
        }
        if (v.kind != fm::json::Json::Str) {
            st.diag_once_locked("nonstring:" + k, "i18n: locale %.*s key '%s' rejected (non-string value); using English fallback",
                                int(locale_code.size()), locale_code.data(), k.c_str());
            continue;
        }
        const char* reason = nullptr;
        if (!valid_entry_text(v.str, reason)) {
            st.diag_once_locked("badval:" + k, "i18n: locale %.*s key '%s' rejected (%s); using English fallback",
                                int(locale_code.size()), locale_code.data(), k.c_str(), reason ? reason : "invalid");
            continue;
        }
        out_map.emplace(k, v.str);
    }
    return true;
}

inline void refresh_pinned_pause_buffers_locked(State& st)
{
    auto resolve = [&](const char* key, const char* en) -> std::string {
        if (!st.active) return en;
        auto it = st.entries.find(key);
        if (it == st.entries.end() || !placeholders_match(it->second, en)) return en;
        // Single-line pause labels must not contain newlines or exceed 255 bytes for the native bridge.
        if (it->second.find_first_of("\r\n\t") != std::string::npos || it->second.size() > 255) return en;
        return it->second;
    };
    st.pause_row_buf = resolve("pause.radio.row", "Custom Radio Settings");
    st.pause_title_buf = resolve("pause.radio.title", "CUSTOM RADIO SETTINGS");
    st.pause_exit_buf = resolve("pause.exit.row", "Exit Game");
    if (lower_ascii(st.pause_row_buf) == lower_ascii(st.pause_exit_buf) ||
        lower_ascii(st.pause_row_buf) == "settings") {
        st.pause_row_buf = "Custom Radio Settings";
    }
}

} // namespace detail

// Canonicalize radio.ini language value: ""/"en" -> "en", "pt-br"/"pt_br" -> "pt-BR", else "" (unknown).
inline std::string normalize_language(std::string_view raw)
{
    const std::string t = detail::lower_ascii(detail::trim_ascii(raw));
    if (t.empty() || t == "en" || t == "en-us" || t == "en_us") return "en";
    if (t == "pt-br" || t == "pt_br") return "pt-BR";
    return {};
}

// Uppercase ASCII and UTF-8 Latin-1 accented letters (á->Á, ã->Ã, ç->Ç, é->É, ê->Ê, í->Í, ó->Ó, ô->Ô, õ->Õ, ú->Ú...)
// for UI headings/tabs/captions, never corrupting multibyte UTF-8 sequences.
inline std::string upper_utf8(std::string_view s)
{
    std::string out;
    out.reserve(s.size());
    for (size_t i = 0; i < s.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        if (c >= 'a' && c <= 'z') {
            out.push_back(char(c - 'a' + 'A'));
        } else if (c == 0xC3 && i + 1 < s.size()) {
            const unsigned char c2 = static_cast<unsigned char>(s[i + 1]);
            // U+00E0..U+00FE except U+00F7 (0xB7, division sign) -> U+00C0..U+00DE
            if (c2 >= 0xA0 && c2 <= 0xBE && c2 != 0xB7) {
                out.push_back(char(0xC3));
                out.push_back(char(c2 - 0x20));
            } else {
                out.push_back(char(c));
                out.push_back(char(c2));
            }
            ++i;
        } else {
            out.push_back(char(c));
        }
    }
    return out;
}

// Initialize once at plugin startup before menus or native hooks consume strings.
inline bool init(std::string_view configured_language,
                 const std::vector<std::filesystem::path>& locale_dirs,
                 LogFn log = nullptr,
                 bool lock_for_session = true)
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    if (st.locked) return st.active;
    st.logger = log;
    st.entries.clear();
    st.warned.clear();
    st.missing_count = 0;
    st.diag_count = 0;
    st.active = false;
    st.language = "en";

    const std::string trimmed = detail::trim_ascii(configured_language);
    const std::string norm = normalize_language(trimmed);
    if (norm.empty()) {
        st.diag_once_locked("lang:" + trimmed,
                            "i18n: unknown language '%s' in radio.ini; using English fallback",
                            trimmed.c_str());
        detail::refresh_pinned_pause_buffers_locked(st);
        st.locked = lock_for_session;
        return false;
    }
    if (norm == "en") {
        detail::refresh_pinned_pause_buffers_locked(st);
        st.locked = lock_for_session;
        return true;
    }

    std::filesystem::path found_path;
    for (const auto& dir : locale_dirs) {
        if (dir.empty()) continue;
        std::error_code ec;
        const auto candidate = dir / (norm + ".json");
        if (std::filesystem::is_regular_file(candidate, ec)) {
            found_path = candidate;
            break;
        }
    }
    if (found_path.empty()) {
        st.diag_once_locked("missing_file:" + norm,
                            "i18n: locale %s catalog file not found; using English fallback",
                            norm.c_str());
        detail::refresh_pinned_pause_buffers_locked(st);
        st.locked = lock_for_session;
        return false;
    }

    std::ifstream in(found_path, std::ios::binary);
    std::ostringstream buf;
    if (in) buf << in.rdbuf();
    if (!in || in.bad()) {
        st.diag_once_locked("unreadable:" + norm,
                            "i18n: locale %s catalog unreadable; using English fallback",
                            norm.c_str());
        detail::refresh_pinned_pause_buffers_locked(st);
        st.locked = lock_for_session;
        return false;
    }

    std::unordered_map<std::string, std::string> parsed;
    std::string err;
    if (!detail::parse_catalog_json(buf.str(), parsed, st, norm, err)) {
        st.diag_once_locked("badjson:" + norm,
                            "i18n: locale %s catalog rejected (%s); using English fallback",
                            norm.c_str(), err.c_str());
        detail::refresh_pinned_pause_buffers_locked(st);
        st.locked = lock_for_session;
        return false;
    }

    st.language = norm;
    st.entries = std::move(parsed);
    st.active = true;
    detail::refresh_pinned_pause_buffers_locked(st);
    if (st.logger) {
        st.logger("i18n: loaded locale %s (%zu entries)", st.language.c_str(), st.entries.size());
    }
    st.locked = lock_for_session;
    return true;
}

// Offline test helpers (never called during a locked live game session unless explicitly unlocked in tests).
inline void reset_for_testing(LogFn log = nullptr)
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    st.locked = false;
    st.active = false;
    st.language = "en";
    st.logger = log;
    st.entries.clear();
    st.warned.clear();
    detail::refresh_pinned_pause_buffers_locked(st);
}

inline bool load_json_for_testing(std::string_view configured_language,
                                  std::string_view json_content,
                                  LogFn log = nullptr)
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    st.locked = false;
    st.logger = log;
    st.entries.clear();
    st.warned.clear();
    st.missing_count = 0;
    st.diag_count = 0;
    st.active = false;
    st.language = "en";

    const std::string trimmed = detail::trim_ascii(configured_language);
    const std::string norm = normalize_language(trimmed);
    if (norm.empty()) {
        st.diag_once_locked("lang:" + trimmed,
                            "i18n: unknown language '%s' in radio.ini; using English fallback",
                            trimmed.c_str());
        detail::refresh_pinned_pause_buffers_locked(st);
        return false;
    }
    if (norm == "en") {
        detail::refresh_pinned_pause_buffers_locked(st);
        return true;
    }
    std::unordered_map<std::string, std::string> parsed;
    std::string err;
    if (!detail::parse_catalog_json(json_content, parsed, st, norm, err)) {
        st.diag_once_locked("badjson:" + norm,
                            "i18n: locale %s catalog rejected (%s); using English fallback",
                            norm.c_str(), err.c_str());
        detail::refresh_pinned_pause_buffers_locked(st);
        return false;
    }
    st.language = norm;
    st.entries = std::move(parsed);
    st.active = true;
    detail::refresh_pinned_pause_buffers_locked(st);
    return true;
}

inline std::string current_language()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.language;
}

inline bool is_localized()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.active;
}

inline size_t diagnostic_count()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.diag_count;
}

inline size_t missing_key_count()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.missing_count;
}

// Session-lifetime views for VISE pause registration and the Rust native pause bridge.
inline std::string_view pause_row_label()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.pause_row_buf;
}

inline std::string_view pause_screen_title()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.pause_title_buf;
}

inline std::string_view pause_exit_label()
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    return st.pause_exit_buf;
}

// Lookup static string by key with automatic English fallback and one-time diagnostic on missing/invalid entries.
inline std::string tr(std::string_view key, std::string_view en_fallback)
{
    auto& st = detail::state();
    std::lock_guard<std::mutex> lk(st.mu);
    if (!st.active) return std::string(en_fallback);
    const std::string k(key);
    const auto it = st.entries.find(k);
    if (it == st.entries.end()) {
        st.diag_once_locked("miss:" + k,
                            "i18n: locale %s missing key '%s'; using English fallback",
                            st.language.c_str(), k.c_str());
        return std::string(en_fallback);
    }
    if (!detail::placeholders_match(it->second, en_fallback)) {
        st.diag_once_locked("param:" + k,
                            "i18n: locale %s key '%s' parameter mismatch; using English fallback",
                            st.language.c_str(), k.c_str());
        return std::string(en_fallback);
    }
    return it->second;
}

// Single-pass named parameter substitution. Never re-scans substituted values (protects user station names
// even if a station is named "{count}", "%s", "Stations" or "Salvar").
inline std::string substitute(std::string_view tmpl, std::initializer_list<Param> params)
{
    std::string out;
    out.reserve(tmpl.size() + 32);
    for (size_t i = 0; i < tmpl.size(); ++i) {
        if (tmpl[i] == '{') {
            const size_t close = tmpl.find('}', i + 1);
            if (close != std::string_view::npos && close > i + 1) {
                const std::string_view name = tmpl.substr(i + 1, close - i - 1);
                bool matched = false;
                for (const auto& p : params) {
                    if (p.name == name) {
                        out.append(p.value.data(), p.value.size());
                        matched = true;
                        break;
                    }
                }
                if (matched) {
                    i = close;
                    continue;
                }
            }
        }
        out.push_back(tmpl[i]);
    }
    return out;
}

inline std::string tr_fmt(std::string_view key,
                          std::string_view en_fallback,
                          std::initializer_list<Param> params)
{
    const std::string tmpl = tr(key, en_fallback);
    return substitute(tmpl, params);
}

// Plural lookup supporting optional .zero, plus .one (count == 1) and .other (count != 1).
// Automatically binds {count} alongside any extra named parameters.
inline std::string tr_plural(std::string_view base_key,
                             long long count,
                             std::string_view en_one,
                             std::string_view en_other,
                             std::initializer_list<Param> extra_params = {},
                             std::string_view en_zero = {})
{
    std::string variant_key(base_key);
    std::string_view en_choice;
    bool use_zero = false;
    if (count == 0) {
        if (!en_zero.empty()) {
            use_zero = true;
        } else {
            auto& st = detail::state();
            std::lock_guard<std::mutex> lk(st.mu);
            if (st.active && st.entries.find(variant_key + ".zero") != st.entries.end()) use_zero = true;
        }
    }
    if (use_zero) {
        variant_key += ".zero";
        en_choice = en_zero.empty() ? en_other : en_zero;
    } else if (count == 1) {
        variant_key += ".one";
        en_choice = en_one;
    } else {
        variant_key += ".other";
        en_choice = en_other;
    }
    const std::string tmpl = tr(variant_key, en_choice);
    const std::string_view tmpl_sv(tmpl);
    const std::string count_str = std::to_string(count);
    std::string out;
    out.reserve(tmpl_sv.size() + 32);
    for (size_t i = 0; i < tmpl_sv.size(); ++i) {
        if (tmpl_sv[i] == '{') {
            const size_t close = tmpl_sv.find('}', i + 1);
            if (close != std::string_view::npos && close > i + 1) {
                const std::string_view name = tmpl_sv.substr(i + 1, close - i - 1);
                if (name == "count") {
                    out += count_str;
                    i = close;
                    continue;
                }
                bool matched = false;
                for (const auto& p : extra_params) {
                    if (p.name == name) {
                        out.append(p.value.data(), p.value.size());
                        matched = true;
                        break;
                    }
                }
                if (matched) {
                    i = close;
                    continue;
                }
            }
        }
        out.push_back(tmpl_sv[i]);
    }
    return out;
}

} // namespace fm::i18n

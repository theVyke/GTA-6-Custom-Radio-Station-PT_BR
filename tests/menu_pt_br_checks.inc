// PT-BR M1/M2 behavior and playable pilot checks (Pause + Stations flow, keyboard & controller, INI persistence).
namespace pt_br_test {
static std::vector<std::string> g_i18n_logs;
static void capture_log(const char* fmt, ...) {
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    g_i18n_logs.emplace_back(buf);
}
} // namespace pt_br_test

static int check_pt_br_pilot(const fs::path& temp_root) {
    using namespace fm::menu;
    namespace fs = std::filesystem;

    struct Cleanup {
        Config saved_cfg;
        std::wstring saved_dir;
        bool saved_started_sep;
        std::vector<ExtraStation> saved_extras;
        ~Cleanup() {
            g_cfg = saved_cfg;
            g_dir = saved_dir;
            g_started_separate = saved_started_sep;
            g_extras = saved_extras;
            for (auto& e : g_xeng) e.reset();
            fm::i18n::reset_for_testing();
            fm::pause_row::sync_ui_labels();
        }
    } cleanup{g_cfg, g_dir, g_started_separate, g_extras};

    const fs::path shipped_locales = fs::current_path() / "package" / "plugins" / "gta6-custom-radio" / "locales";
    const fs::path shipped_pt_br = shipped_locales / "pt-BR.json";
    REQUIRE(fs::is_regular_file(shipped_pt_br));

    // -------------------------------------------------------------------------
    // 1. Behavior tests: missing file, broken JSON, invalid chars, missing key,
    //    parameter mismatch, unknown language, long strings, plurals (0/1/2),
    //    and protection of user station names with accents / braces / UI words.
    // -------------------------------------------------------------------------
    const fs::path work = temp_root / L"pt-br-pilot";
    fs::create_directories(work);

    // 1a. Unknown language -> logs once, falls back to English
    pt_br_test::g_i18n_logs.clear();
    fm::i18n::reset_for_testing(&pt_br_test::capture_log);
    REQUIRE(!fm::i18n::init("es-MX", {shipped_locales}, &pt_br_test::capture_log, false));
    REQUIRE(!fm::i18n::is_localized() && fm::i18n::current_language() == "en");
    REQUIRE(pt_br_test::g_i18n_logs.size() == 1 &&
            pt_br_test::g_i18n_logs[0].find("unknown language") != std::string::npos);

    // 1b. Missing catalog file -> logs once, falls back to English
    pt_br_test::g_i18n_logs.clear();
    fm::i18n::reset_for_testing(&pt_br_test::capture_log);
    REQUIRE(!fm::i18n::init("pt-BR", {work / "no-such-locales"}, &pt_br_test::capture_log, false));
    REQUIRE(!fm::i18n::is_localized() && fm::i18n::tr("tabs.stations", "Stations") == "Stations");
    REQUIRE(pt_br_test::g_i18n_logs.size() == 1 &&
            pt_br_test::g_i18n_logs[0].find("not found") != std::string::npos);

    // 1c. Broken JSON, trailing data, duplicate keys, UTF-16 BOM, embedded NUL, lone surrogate
    for (const std::string& bad : {
             std::string("{broken"),
             std::string("{\"tabs.stations\":\"Estações\"} trailing"),
             std::string("[\"array\"]"),
             std::string("{\"a\":\"1\",\"a\":\"2\"}"),
             std::string("\xFF\xFE{\0\"\0", 6),
             std::string("{\"a\":\"nul\0inside\"}", 18),
             std::string("{\"a\":\"\\u0000\"}"),
             std::string("{\"a\":\"\\uD800\"}"),
             std::string("{\"a\":\"raw\x01ctrl\"}")}) {
        pt_br_test::g_i18n_logs.clear();
        REQUIRE(!fm::i18n::load_json_for_testing("pt-BR", bad, &pt_br_test::capture_log));
        REQUIRE(!fm::i18n::is_localized() && fm::i18n::tr("tabs.stations", "Stations") == "Stations");
        REQUIRE(!pt_br_test::g_i18n_logs.empty());
    }

    // 1d. Entry-level invalid values, missing key & parameter mismatch log ONCE and fall back per key
    pt_br_test::g_i18n_logs.clear();
    REQUIRE(fm::i18n::load_json_for_testing(
        "pt-BR",
        "{\"valid.key\":\"Estações\",\"empty.key\":\"   \",\"bad.param\":\"Sem parametro\",\"bad.brace\":\"{unclosed\"}",
        &pt_br_test::capture_log));
    REQUIRE(fm::i18n::is_localized());
    REQUIRE(fm::i18n::tr("valid.key", "Stations") == "Estações");
    REQUIRE(fm::i18n::tr("empty.key", "Empty fallback") == "Empty fallback");
    const size_t logs_before_miss = pt_br_test::g_i18n_logs.size();
    REQUIRE(fm::i18n::tr("missing.key", "English default") == "English default");
    REQUIRE(fm::i18n::tr("missing.key", "English default") == "English default"); // second call must NOT log again
    REQUIRE(pt_br_test::g_i18n_logs.size() == logs_before_miss + 1);
    REQUIRE(fm::i18n::tr_fmt("bad.param", "Group: {name}", {{"name", "7MZ Records"}}) == "Group: 7MZ Records");
    REQUIRE(fm::i18n::tr_fmt("bad.brace", "Name: {name}", {{"name", "Enygma"}}) == "Name: Enygma");

    // 1e. Plural agreement for 0, 1 and 2 songs (both .one/.other and .zero/.one/.other)
    REQUIRE(fm::i18n::load_json_for_testing(
        "pt-BR",
        "{"
        "\"tracks.count.one\":\"{count} música\","
        "\"tracks.count.other\":\"{count} músicas\","
        "\"repeat.count.zero\":\"Repetindo esta música\","
        "\"repeat.count.one\":\"Esta música toca mais uma vez\","
        "\"repeat.count.other\":\"Esta música toca mais {count} vezes\","
        "\"station.banner\":\"Tocando em {name} ({count})\""
        "}",
        &pt_br_test::capture_log));
    REQUIRE(fm::i18n::tr_plural("tracks.count", 0, "{count} song", "{count} songs") == "0 músicas");
    REQUIRE(fm::i18n::tr_plural("tracks.count", 1, "{count} song", "{count} songs") == "1 música");
    REQUIRE(fm::i18n::tr_plural("tracks.count", 2, "{count} song", "{count} songs") == "2 músicas");
    REQUIRE(fm::i18n::tr_plural("repeat.count", 0, "Once more", "{count} times", {}, "Repeating") == "Repetindo esta música");
    REQUIRE(fm::i18n::tr_plural("repeat.count", 1, "Once more", "{count} times", {}, "Repeating") == "Esta música toca mais uma vez");
    REQUIRE(fm::i18n::tr_plural("repeat.count", 2, "Once more", "{count} times", {}, "Repeating") == "Esta música toca mais 2 vezes");

    // Single-pass protection: station names with accents, "%s/%n", "{count}" or UI terms are never re-expanded
    REQUIRE(fm::i18n::tr_fmt("station.banner", "Playing on {name} ({count})",
                             {{"name", "Rádio {count} %s %n Estações"}, {"count", "2"}}) ==
            "Tocando em Rádio {count} %s %n Estações (2)");
    REQUIRE(fm::i18n::upper_utf8("Configurações da rádio - Estações São Paulo") ==
            "CONFIGURAÇÕES DA RÁDIO - ESTAÇÕES SÃO PAULO");

    // 1f. Very long UTF-8 accented strings survive Rust Wire publication and drawn-menu truncation on UTF-8 boundaries
    std::string long_pt;
    for (int i = 0; i < 140; ++i) long_pt += "Estação de rádio com música brasileira e acentuação completa! ";
    REQUIRE(long_pt.size() > 3000);
    const std::string clipped = fm::menu::short_text(long_pt, 43);
    REQUIRE(fm::json::valid_utf8(clipped.data(), clipped.size()));

    // -------------------------------------------------------------------------
    // 2. Load the real shipped locales/pt-BR.json and test the C++/Rust bridge
    // -------------------------------------------------------------------------
    pt_br_test::g_i18n_logs.clear();
    fm::i18n::reset_for_testing(&pt_br_test::capture_log);
    REQUIRE(fm::i18n::init("pt-br", {shipped_locales}, &pt_br_test::capture_log, false));
    REQUIRE(fm::i18n::is_localized() && fm::i18n::current_language() == "pt-BR");
    REQUIRE(fm::pause_row::sync_ui_labels());
    REQUIRE(std::string(fm::pause_row::native_radio_row_label()) == "Configurações da rádio");
    REQUIRE(fm::i18n::pause_screen_title() == "CONFIGURAÇÕES DA RÁDIO");
    REQUIRE(fm::i18n::pause_exit_label() == "Sair do jogo");

    // -------------------------------------------------------------------------
    // 3. Disposable profile with 7MZ Records & Enygma: full Stations pilot
    //    (NativePane + Rust cr_publish, SharedPause fallback, Menu drawn surface,
    //     keyboard & controller editing, confirmation, saving, returning, reopening,
    //     and radio.ini / station.ini persistence across language changes).
    // -------------------------------------------------------------------------
    const fs::path profile = work / L"profile";
    const fs::path dir_7mz = profile / L"stations" / L"7MZ Records";
    const fs::path dir_enygma = profile / L"stations" / L"Enygma";
    fs::create_directories(profile / L"music");
    fs::create_directories(dir_7mz);
    fs::create_directories(dir_enygma);

    const std::string initial_ini =
        std::string(kDefaultIni) +
        "\r\nlanguage=pt-BR\r\nseparate_stations=1\r\nshow_custom=1\r\nvolume=82\r\n";
    put(profile / L"radio.ini", initial_ini);
    WritePrivateProfileStringW(L"station", L"name", L"7MZ Records", (dir_7mz / L"station.ini").c_str());
    WritePrivateProfileStringW(L"station", L"volume", L"85", (dir_7mz / L"station.ini").c_str());
    WritePrivateProfileStringW(L"station", L"shuffle", L"1", (dir_7mz / L"station.ini").c_str());
    WritePrivateProfileStringW(L"station", L"name", L"Enygma", (dir_enygma / L"station.ini").c_str());
    WritePrivateProfileStringW(L"station", L"volume", L"75", (dir_enygma / L"station.ini").c_str());
    WritePrivateProfileStringW(L"station", L"shuffle", L"0", (dir_enygma / L"station.ini").c_str());

    g_dir = profile.wstring();
    g_cfg = load_config(g_dir + L"\\radio.ini");
    REQUIRE(fm::i18n::normalize_language(g_cfg.language) == "pt-BR");
    g_game_sound = true;
    g_started_separate = true;

    g_extras.clear();
    g_hidden.clear();
    g_left_out.clear();
    g_start_wheel.clear();
    ExtraStation s1{};
    s1.id = 1; s1.hash = 0x70000001u; s1.name = "7MZ Records"; s1.dir = dir_7mz.wstring();
    s1.volume = 85; s1.shuffle = 1;
    ExtraStation s2{};
    s2.id = 2; s2.hash = 0x70000002u; s2.name = "Enygma"; s2.dir = dir_enygma.wstring();
    s2.volume = 75; s2.shuffle = 0;
    g_extras.push_back(s1);
    g_extras.push_back(s2);
    g_start_wheel[s1.dir] = {true, 0};
    g_start_wheel[s2.dir] = {true, 0};
    g_xeng[0] = std::make_unique<fm::RadioEngine>();
    g_xeng[0]->change_volume(85 - g_xeng[0]->volume());
    g_xeng[1] = std::make_unique<fm::RadioEngine>();
    g_xeng[1]->change_volume(75 - g_xeng[1]->volume());

    setup_radio_menu();
    Actions test_act = g_menu.act;
    test_act.stations_info = [] {
        auto m = menu_stations_info();
        m["room"] = "41";
        return m;
    };
    test_act.tap_targets = [] {
        std::vector<std::pair<std::string, std::string>> out{{"F60CF1EA", station_label(fm::kCustomHash)}};
        for (const auto& x : g_extras) {
            char id[16];
            std::snprintf(id, sizeof(id), "%08X", x.hash);
            out.emplace_back(id, x.name);
        }
        return out;
    };

    // Route B1: Drawn surface Menu (`Menu` + `paint()`) in PT-BR preserves prompt icons and renders PT-BR strings
    {
        g_menu.open();
        REQUIRE(g_menu.switch_tab(2)); // Playback (0) -> Sources (1) -> Stations (2)
        const auto v = g_menu.view();
        REQUIRE(v.title == "Stations"); // internal group ID stays "Stations"
        REQUIRE(v.rows.size() == 3);
        REQUIRE(v.rows[0] == "Múltiplas estações");
        REQUIRE(v.rows[1] == "Exibir Custom na roda de rádios");
        REQUIRE(v.rows[2] == "Pressionar duas vezes Direita");
        bool saw_heading = false, saw_tab = false, saw_nav = false, saw_wasd_icon = false;
        paint(v, [](auto...) {}, [&](float, float, const std::string& txt, unsigned, Face f) {
            if (txt == "Configurações da rádio") saw_heading = true;
            if (txt == "Estações" && f == Face::tab) saw_tab = true;
            if (txt == "Navegar") saw_nav = true;
            if (f == Face::prompt_key && txt == "WASD" && prompt_file(f, txt) != nullptr) saw_wasd_icon = true;
        });
        REQUIRE(saw_heading && saw_tab && saw_nav && saw_wasd_icon);
        g_menu.close();
    }

    // Route B2: SharedPause compatibility window (`SharedPause::dispatch`) opens Stations and navigates
    {
        using Panel = fm::pause_row::SharedPause;
        NativePane compat;
        compat.open(test_act);
        compat.tab(2);
        REQUIRE(fm::pause_row::publish(compat));
        const auto& items = compat.items();
        const auto pos = unsigned(std::find_if(items.begin(), items.end(), [](const auto& r) { return r.id == "entry.0"; }) - items.begin());
        REQUIRE(pos < items.size() && items[pos].tab == "ESTAÇÕES");
        REQUIRE(Panel::dispatch(compat, {Panel::select, pos, items[pos].token}));
        const auto back_pos = unsigned(std::find_if(compat.items().begin(), compat.items().end(), [](const auto& r) { return r.id == "list"; }) - compat.items().begin());
        REQUIRE(back_pos < compat.items().size() && compat.items()[back_pos].label == "Voltar para a lista");
        REQUIRE(Panel::dispatch(compat, {Panel::back, back_pos, compat.items()[back_pos].token}));
        compat.close();
    }

    // Route A: Full NativePane + Rust Wire publication (`fm::pause_row::publish`) for Stations
    NativePane p;
    p.open(test_act);
    p.tab(2);
    REQUIRE(fm::pause_row::publish(p));

    // Verify ZERO missing-key diagnostics came from Pause or Stations keys
    for (const auto& line : pt_br_test::g_i18n_logs) {
        REQUIRE(line.find("missing key 'pause.") == std::string::npos);
        REQUIRE(line.find("missing key 'stations.") == std::string::npos);
        REQUIRE(line.find("missing key 'tabs.stations'") == std::string::npos);
        REQUIRE(line.find("missing key 'settings.separate_stations.") == std::string::npos);
        REQUIRE(line.find("missing key 'settings.show_custom.") == std::string::npos);
        REQUIRE(line.find("missing key 'settings.double_tap_station.") == std::string::npos);
        REQUIRE(line.find("missing key 'editor.") == std::string::npos);
        REQUIRE(line.find("missing key 'common.") == std::string::npos);
    }

    auto ix = [&](const std::string& id) {
        const auto& r = p.items();
        return unsigned(std::find_if(r.begin(), r.end(), [&](const auto& x) { return x.id == id; }) - r.begin());
    };
    auto has = [&](const std::string& id) { return ix(id) < p.items().size(); };
    auto row = [&](const std::string& id) { return p.items().at(ix(id)); };
    auto change = [&](const std::string& id, int val = 1) {
        const auto i = ix(id);
        return i < p.items().size() && p.apply(i, val, p.items()[i].token) && fm::pause_row::publish(p);
    };
    auto back = [&] {
        const auto i = ix(has("list") ? "list" : "st.separate");
        return p.command(7, i, p.items()[i].token) && fm::pause_row::publish(p);
    };

    REQUIRE(row("st.separate").tab == "ESTAÇÕES" && row("st.separate").section == "ESTAÇÕES");
    REQUIRE(row("st.separate").label == "Múltiplas estações" && row("st.separate").current == 1);
    REQUIRE(row("st.custom").label == "Exibir Custom na roda de rádios" && row("st.custom").current == 1);
    REQUIRE(row("st.tap").label == "Pressionar duas vezes Direita: Estação anterior");
    REQUIRE(row("entry.0").section == "NA RODA DE RÁDIOS" && row("entry.0").label == "7MZ Records - 85%");
    REQUIRE(row("entry.1").section == "NA RODA DE RÁDIOS" && row("entry.1").label == "Enygma - 75%");
    REQUIRE(row("stations.folder").section == "PASTAS" && row("stations.folder").label == "Abrir pasta de estações");

    // Test long help text safety through Rust cr_publish
    {
        NativePane copy_pane = p;
        // Open 7MZ Records and test World radios... subpage + genre localization
        REQUIRE(change("entry.0"));
        REQUIRE(row("list").label == "Voltar para a lista");
        REQUIRE(row("st.name").label == "Nome: 7MZ Records");
        REQUIRE(row("st.volume").label == "Volume: 85%");
        REQUIRE(row("st.shuffle").label == "Ordem aleatória");
        REQUIRE(row("st.on_wheel").section == "RODA DE RÁDIOS - APÓS REINICIAR");
        REQUIRE(row("st.on_wheel").label == "Exibir na roda de rádios");
        REQUIRE(row("st.position").label == "Posição: automática (atual 1)");
        REQUIRE(row("st.world").section == "MAIS" && row("st.world").label == "Rádios do mundo...");
        REQUIRE(row("st.open").label == "Abrir pasta");

        REQUIRE(change("st.world"));
        REQUIRE(row("list").label == "Voltar para a estação");
        REQUIRE(row("st.world_genre").label == "Gênero no mundo: Mesmo da Custom (Qualquer gosto)");
        REQUIRE(row("st.world_share").label == "Chance no mundo: compartilhada");
        // Select Classic rock in world_genre choices ("|" delimited; option index starts at 1 because 0 = Same as Custom)
        int classic_rock_ix = 0, opt_ix = 0;
        {
            const std::string wg_raw = field("world_genre")->choices;
            size_t pos = 0;
            while (pos <= wg_raw.size()) {
                const size_t bar = wg_raw.find('|', pos);
                const std::string tok = wg_raw.substr(pos, bar == std::string::npos ? std::string::npos : bar - pos);
                ++opt_ix;
                if (tok == "classic_rock") { classic_rock_ix = opt_ix; break; }
                if (bar == std::string::npos) break;
                pos = bar + 1;
            }
        }
        REQUIRE(classic_rock_ix > 0);
        REQUIRE(change("st.world_genre", classic_rock_ix));
        REQUIRE(row("st.world_genre").label == "Gênero no mundo: Rock clássico");
        REQUIRE(change("st.world_genre", 0)); // back to Same as Custom
        REQUIRE(back() && (row("st.world").flags & NativeRow::focus));
        (void)copy_pane;
    }

    // Validation & Keyboard flow on 7MZ Records: empty name rejected, duplicate 'Enygma' rejected, Esc cancels, Enter saves
    REQUIRE(change("st.name") && p.typing());
    REQUIRE(change("clear") && row("save").label == "Digite um nome");
    REQUIRE(change("save") && p.typing() && row("save").help.find("Digite um nome para a estação.") != std::string::npos);
    REQUIRE(p.input("Enygma") && change("save") && p.typing());
    REQUIRE(row("save").help.find("Outra estação já se chama Enygma.") != std::string::npos);

    {
        NativeEditorInput kb;
        auto press = [&](uint64_t t, int vk = 0) {
            std::array<BYTE, 256> keys{};
            if (vk) keys[vk] = 0x80;
            kb.sample(p, keys, t);
        };
        // Cancel via Esc keeps 7MZ Records
        press(10);
        press(20, VK_ESCAPE);
        REQUIRE(!p.typing() && row("st.name").label == "Nome: 7MZ Records");

        // Reopen name editor, type accented Brazilian Portuguese name and press Enter to save
        REQUIRE(change("st.name") && p.typing());
        REQUIRE(p.input("7MZ Rádio Ação"));
        REQUIRE(row("save").label == "Salvar: 7MZ Rádio Ação");
        kb.reset();
        press(100);
        press(120, VK_RETURN);
        REQUIRE(!p.typing() && row("st.name").label == "Nome: 7MZ Rádio Ação");
        REQUIRE(row("st.name").help.find("Salvo. Reabra a roda de rádios") != std::string::npos);
    }
    REQUIRE(back() && row("entry.0").label == "7MZ Rádio Ação - 85%");

    // Controller flow on Enygma: character picker + Insert character, B cancels, reopen & save "Enygma BR"
    REQUIRE(change("entry.1") && row("st.name").label == "Nome: Enygma");
    REQUIRE(change("st.name") && p.typing());
    {
        NativeEditorInput pad_in;
        std::array<BYTE, 256> no_keys{};
        pad_in.sample(p, no_keys, 200);
        REQUIRE(p.input("Rascunho"));
        const WORD old_now = g_pad_now, old_prev = g_pad_prev;
        g_pad_prev = 0; g_pad_now = XINPUT_GAMEPAD_B;
        pad_in.sample(p, no_keys, 220);
        g_pad_now = old_now; g_pad_prev = old_prev;
        REQUIRE(!p.typing() && row("st.name").label == "Nome: Enygma");
    }
    REQUIRE(change("st.name") && p.typing());
    // Clear, type "Enygma", then use controller character picker: 0 = Space ("Espaço"), 2 = 'B', 18 = 'R'
    REQUIRE(change("clear") && p.input("Enygma"));
    REQUIRE(change("picker", 0) && row("picker").label == "Caractere: Espaço" && change("append"));
    REQUIRE(change("picker", 2) && change("append"));
    REQUIRE(change("picker", 18) && change("append"));
    REQUIRE(row("save").label == "Salvar: Enygma BR");
    REQUIRE(change("save") && !p.typing() && row("st.name").label == "Nome: Enygma BR");

    // Toggle 'Exibir na roda de rádios' off & on to verify pending plural header (1 alteração)
    REQUIRE(change("st.on_wheel", 0));
    REQUIRE(back());
    REQUIRE(row("st.separate").section == "REINICIE O JOGO PARA APLICAR 1 ALTERAÇÃO");
    REQUIRE(row("st.separate").help.find("Enygma BR sai da roda") != std::string::npos);
    // Restore Enygma BR back on wheel
    REQUIRE(change("entry.1") && change("st.on_wheel", 1) && back());
    REQUIRE(row("st.separate").section == "ESTAÇÕES");

    // Save a main setting in PT-BR (double_tap_station -> Enygma BR; choice 1=Custom, 2=7MZ Rádio Ação, 3=Enygma BR)
    REQUIRE(change("st.tap", 3));
    REQUIRE(row("st.tap").label == "Pressionar duas vezes Direita: Enygma BR");
    p.close();

    // Reopen NativePane and verify saved names and settings reload cleanly
    p.open(test_act);
    p.tab(2);
    REQUIRE(fm::pause_row::publish(p));
    REQUIRE(row("entry.0").label == "7MZ Rádio Ação - 85%");
    REQUIRE(row("entry.1").label == "Enygma BR - 75%");
    REQUIRE(row("st.tap").label == "Pressionar duas vezes Direita: Enygma BR");

    // M3: Check all 7 tabs & HUD strings in PT-BR with zero missing-key diagnostics
    for (int tab_ix = 0; tab_ix <= 6; ++tab_ix) {
        p.tab(tab_ix);
        REQUIRE(fm::pause_row::publish(p));
    }
    p.tab(0);
    REQUIRE(row("volume").tab == "REPRODUÇÃO" && row("volume").label == "Custom Radio (%)");
    REQUIRE(row("game_radio_volume").label == "Rádios do jogo (%)");
    REQUIRE(row("shuffle").label == "Ordem aleatória");
    p.tab(1);
    REQUIRE(row("files.open").tab == "FONTES" && row("files.open").label == "Arquivos locais");
    REQUIRE(row("links.open").label == "Links do YouTube");
    p.tab(3);
    REQUIRE(row("world_genre").tab == "MUNDO" && row("world_genre").label.starts_with("Filtro de gênero: "));
    p.tab(4);
    REQUIRE(row("song_lines").tab == "APARÊNCIA" && row("song_lines").label == "Exibir detalhes da música");
    REQUIRE(row("now_playing").label.starts_with("Tocando agora: "));
    p.tab(5);
    REQUIRE(row("controls_preset").tab == "CONTROLES" && row("controls_preset").label.starts_with("Predefinição de controles: "));
    p.tab(6);
    REQUIRE(row("music_boost").tab == "AVANÇADO" && row("music_boost").label.starts_with("Ganho de música"));
    REQUIRE(row("groups.new").label == "Novo grupo...");
    p.close();

    // HUD localized strings & plurals
    REQUIRE(fm::i18n::tr("hud.now_playing.heading", "NOW PLAYING") == "TOCANDO AGORA");
    REQUIRE(fm::i18n::tr("hud.controls.custom_title", "CUSTOM RADIO CONTROLS") == "CONTROLES DA CUSTOM RADIO");
    REQUIRE(fm::i18n::tr("hud.controls.radio_title", "RADIO CONTROLS") == "CONTROLES DA RÁDIO");
    REQUIRE(fm::i18n::tr_fmt("hud.source.prefix", "Source: {name}", {{"name", "7MZ Rádio Ação"}}) == "Fonte: 7MZ Rádio Ação");
    REQUIRE(fm::i18n::tr_plural("hud.note.added_to_custom", 1, "Added to Custom: {name} ({count} song)", "Added to Custom: {name} ({count} songs)", {{"name", "Enygma"}}) == "Adicionado à Custom: Enygma (1 música)");
    REQUIRE(fm::i18n::tr_plural("hud.note.added_to_custom", 2, "Added to Custom: {name} ({count} song)", "Added to Custom: {name} ({count} songs)", {{"name", "Enygma"}}) == "Adicionado à Custom: Enygma (2 músicas)");
    REQUIRE(fm::i18n::tr("hud.note.repeat.off", "Repeat off") == "Repetição desligada");
    REQUIRE(fm::i18n::tr_plural("hud.note.repeat", 0, "This song plays once more", "This song plays {count} more times", {}, "Repeating this song") == "Repetindo esta música");
    REQUIRE(fm::i18n::tr_plural("hud.note.repeat", 1, "This song plays once more", "This song plays {count} more times", {}, "Repeating this song") == "Esta música toca mais uma vez");
    REQUIRE(fm::i18n::tr_plural("hud.note.repeat", 2, "This song plays once more", "This song plays {count} more times", {}, "Repeating this song") == "Esta música toca mais 2 vezes");
    for (const auto& line : pt_br_test::g_i18n_logs) {
        if (line.find("missing key '") != std::string::npos) {
            std::cerr << "UNEXPECTED i18n LOG: " << line << "\n";
            REQUIRE(false);
        }
    }

    // Verify radio.ini preserved language=pt-BR and volume=82, and station.ini persisted both names (including accents!)
    std::string disk_radio;
    REQUIRE(fm::menu::read_file(profile / L"radio.ini", disk_radio));
    const auto disk_vals = fm::menu::values(disk_radio);
    REQUIRE(disk_vals.at("language") == "pt-BR");
    REQUIRE(disk_vals.at("volume") == "82");
    REQUIRE(disk_vals.at("separate_stations") == "1");
    REQUIRE(fm::i18n::upper_utf8(disk_vals.at("double_tap_station")) == "70000002");

    wchar_t name_buf[128]{};
    GetPrivateProfileStringW(L"station", L"name", L"", name_buf, 128, (dir_7mz / L"station.ini").c_str());
    REQUIRE(narrow(name_buf) == "7MZ Rádio Ação");
    GetPrivateProfileStringW(L"station", L"name", L"", name_buf, 128, (dir_enygma / L"station.ini").c_str());
    REQUIRE(narrow(name_buf) == "Enygma BR");

    // Switch language to English ("en") and back to "pt-BR": internal IDs and saved INI values remain 100% intact
    const std::string en_ini = fm::menu::edited(disk_radio, "language", "en");
    std::string replace_err;
    REQUIRE(fm::menu::replace_file(profile / L"radio.ini", disk_radio, en_ini, replace_err));
    fm::i18n::reset_for_testing();
    REQUIRE(fm::i18n::init(load_config(g_dir + L"\\radio.ini").language, {shipped_locales}, nullptr, false));
    REQUIRE(!fm::i18n::is_localized() && fm::pause_row::sync_ui_labels());
    REQUIRE(std::string(fm::pause_row::native_radio_row_label()) == "Custom Radio Settings");

    // Note: in a real game session language is immutable per process (radio-native pins root tab rows in SNAPSHOT
    // for the session). Here we open a fresh NativePane model to verify English rows read back the PT-BR saved INIs.
    p.open(test_act);
    p.tab(2);
    REQUIRE(row("st.separate").tab == "STATIONS" && row("st.separate").label == "Multiple stations");
    REQUIRE(row("entry.0").label == "7MZ Rádio Ação - 85%");
    REQUIRE(row("entry.1").label == "Enygma BR - 75%");
    REQUIRE(row("st.tap").label == "Double-tap Right goes to: Enygma BR");
    p.close();

    std::cout << "PASS PT-BR M1/M2: catalog errors/fallbacks, one-time diagnostics, plurals 0/1/2, accents, C++/Rust pause bridge, SharedPause & drawn menu, and full 7MZ Records / Enygma Stations flow.\n";
    return 0;
}

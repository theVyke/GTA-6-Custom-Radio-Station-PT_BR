"""Generates and verifies the complete English UI reference inventory (tools/i18n/inventory_en.jsonl).

Reads src/menu_catalog.inc (all 138 settings; separates the 106 visible UI settings from the 32 INI-only ones)
and combines them with the complete structured inventory of Pause, Tabs, Stations, Sources, Playback, World,
Appearance, Controls, Advanced, Editor/Dialogs, SharedPause, and HUD strings.

Usage:
    python tools/export_i18n_inventory.py
    python tools/export_i18n_inventory.py --check
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG_INC = ROOT / "src" / "menu_catalog.inc"
INVENTORY_PATH = ROOT / "tools" / "i18n" / "inventory_en.jsonl"
INI_EXCLUDED_PATH = ROOT / "tools" / "i18n" / "excluded_ini_only.json"

GROUP_TO_SCREEN = {
    "Playback & volume": "Playback",
    "Music sources": "Sources",
    "Stations": "Stations",
    "World radios": "World",
    "Wheel & appearance": "Appearance",
    "Controls": "Controls",
}

SAME_AS_EN_EXCEPTIONS = {
    "Volume": "Termo idêntico em português e inglês",
    "Volume: {volume}%": "Termo 'Volume' e formato percentual idênticos em português e inglês",
    "Custom": "Nome próprio padrão da estação principal do mod",
    "Custom Radio": "Nome próprio da estação/mod principal",
    "Player": "Termo técnico consagrado em português para reprodutor de mídia",
    "Spotify": "Marca registrada",
    "Apple Music": "Marca registrada",
    "TIDAL": "Marca registrada",
    "YouTube": "Marca registrada",
    "Plex": "Marca registrada",
    "Subsonic": "Nome próprio de protocolo/servidor",
    "Spotifast / Soloist": "Nomes próprios de componentes técnicos",
    "Xbox": "Marca registrada",
    "PlayStation": "Marca registrada",
    "DualSense": "Marca registrada",
    "Hip-hop": "Gênero musical consagrado",
    "Grime": "Gênero musical consagrado",
    "Synth pop": "Gênero musical consagrado",
    "Pop R&B": "Gênero musical consagrado",
    "Pop": "Gênero musical consagrado",
    "Punk": "Gênero musical consagrado",
    "Surf": "Gênero musical consagrado",
    "Rock": "Gênero musical consagrado",
    "Dance": "Gênero musical consagrado",
    "Country": "Gênero musical consagrado",
    "Reggae": "Gênero musical consagrado",
    "Smooth jazz": "Gênero musical consagrado",
    "Jazz": "Gênero musical consagrado",
    "Soul": "Gênero musical consagrado",
    "Funk": "Gênero musical consagrado",
    "Motown": "Marca/estilo musical consagrado",
    "Blues": "Gênero musical consagrado",
    "Metal": "Gênero musical consagrado",
    "Nu metal": "Gênero musical consagrado",
    "Thrash metal": "Gênero musical consagrado",
    "Club EDM": "Gênero musical consagrado",
    "Club house": "Gênero musical consagrado",
    "Club techno": "Gênero musical consagrado",
    "Club pop": "Gênero musical consagrado",
    "Club dance": "Gênero musical consagrado",
}

PARAM_RE = re.compile(r"\{([a-z0-9_]+)\}")


def extract_params(text: str) -> list[str]:
    return sorted(set(PARAM_RE.findall(text)))


def parse_cpp_catalog(path: pathlib.Path) -> tuple[list[dict], list[dict]]:
    """Parse all Field initializers in src/menu_catalog.inc."""
    raw = path.read_text(encoding="utf-8")
    visible: list[dict] = []
    ini_only: list[dict] = []
    lines = raw.splitlines()
    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip().rstrip(",")
        if not stripped:
            continue
        assert stripped.startswith("{") and stripped.endswith("}"), f"Unexpected line {line_no}: {line}"
        inner = stripped[1:-1]
        tokens: list[str] = []
        i = 0
        n = len(inner)
        while i < n:
            while i < n and inner[i] in " \t":
                i += 1
            if i >= n:
                break
            if inner[i] == '"':
                i += 1
                buf: list[str] = []
                while i < n and inner[i] != '"':
                    if inner[i] == "\\" and i + 1 < n:
                        i += 1
                        esc = inner[i]
                        if esc == "n":
                            buf.append("\n")
                        elif esc == "t":
                            buf.append("\t")
                        elif esc == "r":
                            buf.append("\r")
                        else:
                            buf.append(esc)
                    else:
                        buf.append(inner[i])
                    i += 1
                i += 1  # closing quote
                tokens.append("".join(buf))
                while i < n and inner[i] != ",":
                    i += 1
                if i < n and inner[i] == ",":
                    i += 1
            else:
                j = inner.find(",", i)
                if j == -1:
                    tokens.append(inner[i:].strip())
                    break
                tokens.append(inner[i:j].strip())
                i = j + 1
        assert len(tokens) in (11, 12), f"Unexpected field count {len(tokens)} at line {line_no}"
        key, label, group, default, kind, choices, low, high, restart, tier, desc = tokens[:11]
        note = tokens[11] if len(tokens) == 12 else ""
        item = {
            "key": key,
            "label": label,
            "group": group,
            "default": default,
            "kind": kind,
            "choices": choices,
            "restart": restart == "true",
            "tier": tier.replace("Tier::", ""),
            "description": desc,
            "note": note,
            "line": line_no,
        }
        if item["tier"] == "ini":
            ini_only.append(item)
        else:
            visible.append(item)
    assert len(visible) == 106 and len(ini_only) == 32, (
        f"Expected 106 visible + 32 ini settings, got {len(visible)} + {len(ini_only)}"
    )
    return visible, ini_only


def make_entry(
    key: str,
    en: str,
    screen: str,
    role: str,
    context: str,
    source: str,
    max_chars: int = 80,
    pilot: bool = False,
    plural_group: str | None = None,
) -> dict:
    params = extract_params(en)
    rec: dict = {
        "key": key,
        "en": en,
        "screen": screen,
        "role": role,
        "context": context,
        "parameters": params,
        "max_chars": max_chars,
        "pilot": pilot,
        "source": source,
    }
    if plural_group:
        rec["plural_group"] = plural_group
    if en in SAME_AS_EN_EXCEPTIONS:
        rec["allow_same_as_en"] = True
        rec["same_reason"] = SAME_AS_EN_EXCEPTIONS[en]
    return rec


def build_inventory() -> tuple[list[dict], list[dict]]:
    visible_fields, ini_fields = parse_cpp_catalog(CATALOG_INC)
    entries: list[dict] = []

    def add(
        key: str,
        en: str,
        screen: str,
        role: str,
        context: str,
        source: str,
        max_chars: int = 80,
        pilot: bool = False,
        plural_group: str | None = None,
    ) -> None:
        entries.append(
            make_entry(
                key=key,
                en=en,
                screen=screen,
                role=role,
                context=context,
                source=source,
                max_chars=max_chars,
                pilot=pilot,
                plural_group=plural_group,
            )
        )

    # 1. Pause entry, native screen title & compatibility panel (M2 Pilot)
    add("pause.radio.row", "Custom Radio Settings", "Pause", "pause_row",
        "Entrada principal no menu de pausa (logo abaixo de Configurações)",
        "third_party/radio-native/src/pause_entries.rs:653,1108; src/menu_vise_pause.hpp:113", 34, True)
    add("pause.radio.title", "CUSTOM RADIO SETTINGS", "Pause", "screen_title",
        "Título em caixa alta no topo da tela nativa de configurações da rádio",
        "third_party/radio-native/src/native_screen.rs:168", 36, True)
    add("pause.radio.heading", "Custom Radio Settings", "Pause", "screen_title",
        "Título da janela/painel desenhado pelo plugin",
        "src/menu_draw.hpp:72; src/menu_shared_pause.hpp:228", 36, True)
    add("pause.exit.row", "Exit Game", "Pause", "pause_row",
        "Entrada opcional para sair do jogo na barra lateral de pausa e aba Avançado",
        "src/menu_vise_pause.hpp:114; src/menu_native.inc:494", 28, True)
    add("pause.shared.launch_f7", "Custom Radio Settings  (F7)", "Pause", "button",
        "Botão compacto no canto inferior esquerdo do painel alternativo de compatibilidade",
        "src/menu_shared_pause.hpp:235", 34, True)
    add("pause.shared.select", "Select", "Pause", "button",
        "Botão Selecionar no painel alternativo de pausa", "src/menu_shared_pause.hpp:241", 18, True)
    add("pause.shared.restore_default", "Restore default", "Pause", "button",
        "Botão Restaurar padrão no painel alternativo e rodapé", "src/menu_shared_pause.hpp:242", 22, True)
    add("pause.shared.restore_tab", "Restore tab", "Pause", "button",
        "Botão Restaurar aba no painel alternativo de pausa", "src/menu_shared_pause.hpp:242", 20, True)
    add("pause.shared.back", "Back", "Pause", "button",
        "Botão Voltar no painel alternativo e rodapé", "src/menu_shared_pause.hpp:242", 16, True)
    add("pause.shared.on_suffix", "   On", "Pause", "status",
        "Sufixo de opção ligada na lista do painel alternativo", "src/menu_shared_pause.hpp:187", 14, True)
    add("pause.shared.off_suffix", "   Off", "Pause", "status",
        "Sufixo de opção desligada na lista do painel alternativo", "src/menu_shared_pause.hpp:187", 16, True)
    add("pause.shared.locked_suffix", "   (locked)", "Pause", "status",
        "Sufixo de opção bloqueada na lista do painel alternativo", "src/menu_shared_pause.hpp:190", 18, True)

    # 2. Top-level Tabs (tabs.stations is part of M2 Pilot; others M3)
    add("tabs.playback", "Playback", "Tabs", "tab",
        "Aba Reprodução", "src/menu_settings_layout.hpp:14", 18, False)
    add("tabs.sources", "Sources", "Tabs", "tab",
        "Aba Fontes", "src/menu_settings_layout.hpp:15", 16, False)
    add("tabs.stations", "Stations", "Tabs", "tab",
        "Aba Estações (marco piloto M2)", "src/menu_settings_layout.hpp:16", 18, True)
    add("tabs.world", "World", "Tabs", "tab",
        "Aba Mundo", "src/menu_settings_layout.hpp:17", 16, False)
    add("tabs.appearance", "Appearance", "Tabs", "tab",
        "Aba Aparência", "src/menu_settings_layout.hpp:18", 20, False)
    add("tabs.controls", "Controls", "Tabs", "tab",
        "Aba Controles", "src/menu_settings_layout.hpp:19", 18, False)
    add("tabs.advanced", "Advanced", "Tabs", "tab",
        "Aba Avançado", "src/menu_settings_layout.hpp:20", 18, False)

    # Drawn menu group headings
    add("tabs.group.playback", "Playback & volume", "Playback", "section",
        "Título longo da categoria Reprodução e volume no painel desenhado", "src/menu_settings_layout.hpp:14", 32, False)
    add("tabs.group.sources", "Music sources", "Sources", "section",
        "Título longo da categoria Fontes de música no painel desenhado", "src/menu_settings_layout.hpp:15", 32, False)
    add("tabs.group.stations", "Stations", "Stations", "section",
        "Título da categoria Estações no painel desenhado e seção principal", "src/menu_settings_layout.hpp:16", 28, True)
    add("tabs.group.world", "World radios", "World", "section",
        "Título longo da categoria Rádios do mundo no painel desenhado", "src/menu_settings_layout.hpp:17", 32, False)
    add("tabs.group.appearance", "Wheel & appearance", "Appearance", "section",
        "Título longo da categoria Roda e aparência no painel desenhado", "src/menu_settings_layout.hpp:18", 32, False)
    add("tabs.group.controls", "Controls", "Controls", "section",
        "Título longo da categoria Controles no painel desenhado", "src/menu_settings_layout.hpp:19", 28, False)
    add("tabs.group.advanced", "Advanced settings", "Advanced", "section",
        "Título longo da categoria Configurações avançadas no painel desenhado", "src/menu_ui.cpp:36", 34, False)

    # 3. All 106 visible settings from src/menu_catalog.inc
    for f in visible_fields:
        k = f["key"]
        scr = "Advanced" if f["tier"] == "advanced" else GROUP_TO_SCREEN.get(f["group"], "Advanced")
        is_pilot = (scr == "Stations")
        # station_name label & description are reused by @station_name when renaming a station in Stations
        label_desc_pilot = is_pilot or (k == "station_name")
        role_map = {"bool": "toggle", "choice": "choice", "int": "slider", "float": "slider",
                    "text": "action", "color": "action", "key": "action", "pad": "action"}
        role = role_map.get(f["kind"], "label")
        src = f"src/menu_catalog.inc:{f['line']}"
        add(f"settings.{k}.label", f["label"], scr, role,
            f"Rótulo da opção '{k}' ({f['group']})", src, 42, label_desc_pilot)
        add(f"settings.{k}.description", f["description"], scr, "description",
            f"Descrição principal da opção '{k}'", src, 120, label_desc_pilot)
        if f["note"]:
            add(f"settings.{k}.note", f["note"], scr, "note",
                f"Texto complementar de ajuda da opção '{k}'", src, 520, is_pilot)

    # Native placement label overrides in src/menu_native.inc where text differs from menu_catalog.inc
    native_label_overrides = [
        ("volume", "Playback", "Custom Radio", "src/menu_native.inc:367"),
        ("game_radio_volume", "Playback", "Built-in stations", "src/menu_native.inc:368"),
        ("pad_wheel_next_track", "Controls", "Next song", "src/menu_native.inc:28"),
        ("pad_wheel_prev_track", "Controls", "Previous song", "src/menu_native.inc:29"),
        ("pad_wheel_source", "Controls", "Next source", "src/menu_native.inc:31"),
        ("pad_wheel_hold_next_source", "Controls", "Next source (hold)", "src/menu_native.inc:32"),
        ("pad_wheel_hold_prev_source", "Controls", "Previous source (hold)", "src/menu_native.inc:33"),
        ("pad_wheel_pause", "Controls", "Play / pause (hold)", "src/menu_native.inc:35"),
        ("pad_wheel_hold_repeat", "Controls", "Repeat song (hold)", "src/menu_native.inc:37"),
        ("pad_wheel_vol_up", "Controls", "Volume up", "src/menu_native.inc:40"),
        ("pad_wheel_vol_down", "Controls", "Volume down", "src/menu_native.inc:41"),
        ("volume_step", "Controls", "Volume step (%)", "src/menu_native.inc:42"),
        ("key_pause", "Controls", "Play / pause", "src/menu_native.inc:44"),
        ("key_next_track", "Controls", "Next song", "src/menu_native.inc:45"),
        ("key_prev_track", "Controls", "Previous song", "src/menu_native.inc:46"),
        ("key_next_source", "Controls", "Next source", "src/menu_native.inc:47"),
        ("key_prev_source", "Controls", "Previous source", "src/menu_native.inc:48"),
        ("key_vol_up", "Controls", "Volume up", "src/menu_native.inc:49"),
        ("key_vol_down", "Controls", "Volume down", "src/menu_native.inc:50"),
        ("key_scrub_fwd", "Controls", "Seek forward", "src/menu_native.inc:51"),
        ("key_scrub_back", "Controls", "Rewind", "src/menu_native.inc:52"),
        ("key_shuffle", "Controls", "Toggle shuffle", "src/menu_native.inc:53"),
        ("key_repeat", "Controls", "Repeat song", "src/menu_native.inc:54"),
        ("key_toggle", "Controls", "Toggle Custom Radio", "src/menu_native.inc:55"),
        ("music_boost", "Advanced", "Music boost", "src/menu_native.inc:57"),
        ("level_target", "Advanced", "Target loudness", "src/menu_native.inc:59"),
        ("now_playing_seconds", "Advanced", "Now Playing time (ms)", "src/menu_native.inc:60"),
        ("youtube_cache_mb", "Advanced", "Cache size (MiB)", "src/menu_native.inc:61"),
        ("youtube_preload", "Advanced", "Preload", "src/menu_native.inc:62"),
        ("youtube_preload_mb", "Advanced", "Preload size (MiB)", "src/menu_native.inc:64"),
        ("spotify_player", "Advanced", "Player", "src/menu_native.inc:65"),
        ("spotify_boost", "Advanced", "Spotify boost", "src/menu_native.inc:67"),
        ("soloist_prepare_early", "Advanced", "Prepare early", "src/menu_native.inc:68"),
        ("soloist_volume_mode", "Advanced", "In-app mode", "src/menu_native.inc:69"),
        ("soloist_game_volume", "Advanced", "In-app volume (%)", "src/menu_native.inc:70"),
        ("soloist_restore_volume", "Advanced", "Restore on exit", "src/menu_native.inc:71"),
        ("apple_music_player", "Advanced", "Player", "src/menu_native.inc:72"),
        ("apple_music_boost", "Advanced", "Apple Music boost", "src/menu_native.inc:74"),
    ]
    for k, scr, lbl, src in native_label_overrides:
        add(f"settings.{k}.native_label", lbl, scr, "label",
            f"Rótulo compacto na tela nativa para '{k}'", src, 38, False)

    # 4. Complete Stations Flow + Groups + Station Editor/Confirmations (M2 Pilot = True)
    add("stations.section.main", "Stations", "Stations", "section",
        "Cabeçalho da seção principal da aba Estações quando não há alterações pendentes",
        "src/menu_native.inc:598", 38, True)
    add("stations.pending_changes.one", "Restart the game to apply {count} change", "Stations", "section",
        "Cabeçalho da seção principal quando há 1 alteração aguardando reinício",
        "src/menu_native.inc:598", 52, True, "stations.pending_changes")
    add("stations.pending_changes.other", "Restart the game to apply {count} changes", "Stations", "section",
        "Cabeçalho da seção principal quando há múltiplas alterações aguardando reinício",
        "src/menu_native.inc:598", 52, True, "stations.pending_changes")
    add("stations.separate.needs_game_sound",
        "Needs music through the game's speakers: set game_sound=1 in radio.ini and restart the game.",
        "Stations", "help", "Aviso quando game_sound está desligado na aba Estações",
        "src/menu_native.inc:604", 160, True)
    add("stations.separate.needs_wheel_mode",
        "Needs the radio wheel mode: set mode=wheel in radio.ini.",
        "Stations", "help", "Aviso quando mode não é wheel na aba Estações",
        "src/menu_native.inc:605", 140, True)
    add("stations.separate.restart_note",
        "Restart the game for this change to take effect. Turning it off keeps your folders and their settings, but songs that are only in the stations folder don't play.",
        "Stations", "help", "Nota de reinício da opção Múltiplas estações",
        "src/menu_native.inc:606", 240, True)
    add("stations.separate.saved_changes_prefix", "Saved, and used the next time the game starts:",
        "Stations", "help", "Prefixo da lista de alterações salvas que aguardam reinício",
        "src/menu_native.inc:607", 80, True)
    add("stations.tap.previous_station", "Previous station", "Stations", "choice_value",
        "Opção padrão de 'Pressionar duas vezes Direita vai para'",
        "src/menu_native.inc:619", 28, True)
    add("stations.custom.back_on_wheel", "Custom is back on the radio wheel.", "Stations", "status",
        "Mensagem ao religar Custom na roda de rádios", "src/menu_native.inc:820", 64, True)
    add("stations.custom.off_wheel", "Custom is off the radio wheel.", "Stations", "status",
        "Mensagem ao ocultar Custom da roda de rádios", "src/menu_native.inc:820", 64, True)

    add("stations.section.on_wheel", "On the radio wheel", "Stations", "section",
        "Cabeçalho das estações ativas na roda de rádios", "src/menu_native.inc:639", 40, True)
    add("stations.section.on_wheel_full", "On the radio wheel: full", "Stations", "section",
        "Cabeçalho quando todas as vagas da roda de rádios estão ocupadas", "src/menu_native.inc:638", 44, True)
    add("stations.wheel_places_left.one", "On the radio wheel: {count} place left", "Stations", "section",
        "Cabeçalho quando resta 1 vaga na roda de rádios",
        "src/menu_native.inc:639", 48, True, "stations.wheel_places_left")
    add("stations.wheel_places_left.other", "On the radio wheel: {count} places left", "Stations", "section",
        "Cabeçalho quando restam poucas vagas (2-5) na roda de rádios",
        "src/menu_native.inc:639", 48, True, "stations.wheel_places_left")
    add("stations.section.not_on_wheel", "Not on the radio wheel", "Stations", "section",
        "Cabeçalho das estações ocultas ou sem vaga na roda", "src/menu_native.inc:653", 42, True)
    add("stations.section.folders", "Folders", "Stations", "section",
        "Cabeçalho da seção de pastas na aba Estações", "src/menu_native.inc:661", 28, True)
    add("stations.section.after_restart", "After a restart", "Stations", "section",
        "Cabeçalho de opções aplicadas após reiniciar em estação de grupo", "src/menu_native.inc:736", 36, True)
    add("stations.section.wheel_after_restart", "Radio wheel - after a restart", "Stations", "section",
        "Cabeçalho de opções da roda aplicadas após reiniciar", "src/menu_native.inc:740", 44, True)
    add("stations.section.more", "More", "Stations", "section",
        "Cabeçalho de ações adicionais da estação", "src/menu_native.inc:737,753", 24, True)
    add("stations.section.group_title", "Group: {name}", "Stations", "section",
        "Cabeçalho da página de um grupo de estações", "src/menu_native.inc:673,706", 44, True)
    add("stations.section.stations_in_group", "Stations in {name}", "Stations", "section",
        "Cabeçalho listando as estações pertencentes a um grupo", "src/menu_native.inc:696", 44, True)

    add("stations.list.previous", "Previous stations", "Stations", "action",
        "Ação de paginação para ver a página anterior de estações", "src/menu_native.inc:658,697", 32, True)
    add("stations.list.previous_help", "Go back to the previous part of the list.", "Stations", "help",
        "Ajuda da paginação anterior", "src/menu_native.inc:658,697", 80, True)
    add("stations.list.more", "More stations", "Stations", "action",
        "Ação de paginação para ver mais estações", "src/menu_native.inc:660,703", 32, True)
    add("stations.list.more_help", "Show the next part of the list.", "Stations", "help",
        "Ajuda da paginação seguinte", "src/menu_native.inc:660,703", 80, True)
    add("stations.folder.open", "Open stations folder", "Stations", "action",
        "Ação para abrir a pasta stations no Explorer", "src/menu_native.inc:661", 34, True)
    add("stations.folder.open_help_started",
        "Each folder in it is a station: put songs and a logo.png in it.\n\nNew folders show up after a restart.",
        "Stations", "help", "Ajuda de Abrir pasta de estações com Múltiplas estações já ativo",
        "src/menu_native.inc:661", 200, True)
    add("stations.folder.open_help_stopped",
        "Each folder in it is a station: put songs and a logo.png in it.\n\nNew folders show up after a restart, with Multiple stations on.",
        "Stations", "help", "Ajuda de Abrir pasta de estações com Múltiplas estações ainda inativo",
        "src/menu_native.inc:661", 220, True)
    add("stations.folder.opened_msg", "Opened your stations folder.", "Stations", "status",
        "Confirmação ao abrir a pasta stations", "src/menu_integration.inc:388", 64, True)
    add("stations.folder.open_error", "Could not open the stations folder.", "Stations", "error",
        "Erro ao tentar abrir a pasta stations", "src/menu_integration.inc:388", 64, True)

    add("stations.group.row_label", "{name} (group of {count})", "Stations", "action",
        "Rótulo de um grupo na lista da roda de rádios", "src/menu_native.inc:646", 44, True)
    add("stations.group.row_help_suffix",
        "Select to see its stations. The group's own name, place and world radios: Advanced tab, Groups.",
        "Stations", "help", "Instrução ao selecionar um grupo na aba Estações",
        "src/menu_native.inc:647", 160, True)

    add("stations.nav.return_to_list", "Return to list", "Stations", "action",
        "Voltar da página da estação para a lista de estações", "src/menu_native.inc:673", 32, True)
    add("stations.nav.return_to_station", "Return to station", "Stations", "action",
        "Voltar da subpágina Rádios do mundo para a estação", "src/menu_native.inc:673", 32, True)
    add("stations.nav.return_to_group_settings", "Return to {name} settings", "Stations", "action",
        "Voltar da subpágina Rádios do mundo para os ajustes do grupo", "src/menu_native.inc:673", 42, True)
    add("stations.nav.return_to_advanced", "Return to Advanced", "Stations", "action",
        "Voltar dos ajustes do grupo para a aba Avançado", "src/menu_native.inc:673", 32, True)
    add("stations.nav.return_to_group", "Return to {name}", "Stations", "action",
        "Voltar de uma estação membro para a página do seu grupo", "src/menu_native.inc:673", 38, True)

    # Station detail page items
    add("stations.item.name_row", "Name: {name}", "Stations", "action",
        "Linha que exibe o nome atual da estação ou grupo e abre o editor",
        "src/menu_native.inc:707,712", 44, True)
    add("stations.item.group_name_help", "Change the group's name on the radio wheel.\n\nReopen the radio wheel to see it.",
        "Stations", "help", "Ajuda para renomear grupo", "src/menu_native.inc:707", 140, True)
    add("stations.item.member_name_help", "Change the station's name.",
        "Stations", "help", "Ajuda para renomear estação dentro de um grupo", "src/menu_native.inc:712", 80, True)
    add("stations.item.station_name_help", "Change the name shown on the radio wheel.\n\nReopen the radio wheel to see it.",
        "Stations", "help", "Ajuda para renomear estação na roda", "src/menu_native.inc:712", 140, True)
    add("stations.item.volume_row", "Volume: {volume}%", "Stations", "slider",
        "Controle deslizante de volume próprio da estação", "src/menu_native.inc:715", 32, True)
    add("stations.item.volume_help_engine",
        "Set this station's volume.\n\nThe volume keys change it too while the station plays in your car.",
        "Stations", "help", "Ajuda do volume quando a estação possui motor próprio",
        "src/menu_native.inc:715", 160, True)
    add("stations.item.volume_help_empty_member",
        "This station has no songs yet: put some in its folder and restart the game.",
        "Stations", "help", "Ajuda do volume quando a estação do grupo ainda não tem músicas",
        "src/menu_native.inc:716", 140, True)
    add("stations.item.volume_help_uses_custom",
        "This station plays Custom's music, at Custom's volume.",
        "Stations", "help", "Ajuda do volume quando a estação usa o áudio da Custom",
        "src/menu_native.inc:717", 120, True)
    add("stations.item.shuffle_label", "Shuffle", "Stations", "toggle",
        "Alternador de ordem aleatória da estação", "src/menu_native.inc:719", 28, True)
    add("stations.item.shuffle_help_local", "Play this station's songs in random order.\n\nStarts with the next song.",
        "Stations", "help", "Ajuda de Ordem aleatória para estação local", "src/menu_native.inc:719", 140, True)
    add("stations.item.shuffle_help_nonlocal", "Only for stations that play the songs in their folder.",
        "Stations", "help", "Ajuda de Ordem aleatória quando desabilitado para streaming",
        "src/menu_native.inc:720", 120, True)
    add("stations.item.group_row", "Group: {name}", "Stations", "choice",
        "Seletor do grupo ao qual a estação pertence", "src/menu_native.inc:729", 38, True)
    add("stations.item.group_none", "None", "Stations", "choice_value",
        "Valor quando a estação não pertence a nenhum grupo", "src/menu_native.inc:729", 20, True)
    add("stations.item.group_help_has_groups",
        "The group this station is in. None: a station on its own.\n\nA group takes one place on the radio wheel; while it plays, the source button switches between its stations.\n\nIts folder moves the next time the game starts.",
        "Stations", "help", "Ajuda do seletor Grupo quando já existem grupos criados",
        "src/menu_native.inc:730", 300, True)
    add("stations.item.group_help_no_groups",
        "The group this station is in. None: a station on its own.\n\nA group takes one place on the radio wheel; while it plays, the source button switches between its stations.\n\nNo groups yet: make one in the Advanced tab (Groups, New group).",
        "Stations", "help", "Ajuda do seletor Grupo quando não há grupos",
        "src/menu_native.inc:730", 320, True)
    add("stations.item.on_wheel_label", "Show on the radio wheel", "Stations", "toggle",
        "Alternador para exibir ou ocultar a estação na roda após reiniciar",
        "src/menu_native.inc:741", 36, True)
    add("stations.item.on_wheel_help",
        "Off: not on the wheel and not played in the world. Its folder, music and settings are kept.\n\nTakes effect the next time the game starts.",
        "Stations", "help", "Ajuda de Exibir na roda de rádios", "src/menu_native.inc:741", 220, True)
    add("stations.item.position_numbered", "Position: {pos}", "Stations", "slider",
        "Posição fixa escolhida para a estação na roda", "src/menu_native.inc:747", 28, True)
    add("stations.item.position_auto", "Position: automatic", "Stations", "slider",
        "Posição automática quando a estação não está na roda no momento", "src/menu_native.inc:747", 32, True)
    add("stations.item.position_auto_now", "Position: automatic (now {place})", "Stations", "slider",
        "Posição automática exibindo a posição atual na roda", "src/menu_native.inc:747", 40, True)
    add("stations.item.position_help",
        "Its place among your stations on the radio wheel: 1 is right after Custom.\n\nAutomatic: the next free place, by station number.\n\nTakes effect the next time the game starts.",
        "Stations", "help", "Ajuda do controle de Posição na roda", "src/menu_native.inc:748", 240, True)
    add("stations.item.world_action", "World radios...", "Stations", "action",
        "Abre a subpágina de gênero e chance da estação nos carros/locais do mundo",
        "src/menu_native.inc:708,753", 32, True)
    add("stations.item.world_group_help", "Choose which cars and places can play this group, and how often.",
        "Stations", "help", "Ajuda de Rádios do mundo para um grupo", "src/menu_native.inc:708", 120, True)
    add("stations.item.world_station_help", "Choose which cars and places can play this station, and how often.",
        "Stations", "help", "Ajuda de Rádios do mundo para uma estação ativa", "src/menu_native.inc:753", 120, True)
    add("stations.item.world_inactive_suffix", "Only while it's on the radio wheel.",
        "Stations", "help", "Complemento para estação fora da roda", "src/menu_native.inc:754", 80, True)
    add("stations.item.open_folder", "Open folder", "Stations", "action",
        "Abre a pasta desta estação no Explorer", "src/menu_native.inc:709,737,755", 28, True)

    # Station World subpage
    add("stations.world.genre_row", "World genre: {genre}", "Stations", "choice",
        "Gênero da estação no mundo", "src/menu_native.inc:681", 44, True)
    add("stations.world.same_as_custom", "Same as Custom ({genre})", "Stations", "choice_value",
        "Valor padrão herdando o filtro de gênero da Custom", "src/menu_native.inc:681", 38, True)
    add("stations.world.genre_help",
        "Choose which cars and places can play this station.\n\nSame as Custom: Custom's genre filter.\nAny taste: set the chance below.\nOff: only you can tune in.\nA genre: cars and places that like it may tune in.",
        "Stations", "help", "Ajuda do filtro de gênero da estação no mundo", "src/menu_native.inc:682", 280, True)
    add("stations.world.share_shared", "World chance: shared", "Stations", "slider",
        "Chance compartilhada com a Custom", "src/menu_native.inc:686", 36, True)
    add("stations.world.share_percent", "World chance: {share}%", "Stations", "slider",
        "Chance percentual própria da estação no mundo", "src/menu_native.inc:686", 36, True)
    add("stations.world.share_help_any",
        "How often cars and places choose this station.\n\nShared (far left): Custom Radio chance is shared by Custom and the stations without a chance of their own.",
        "Stations", "help", "Ajuda da chance no mundo quando o gênero é Qualquer gosto",
        "src/menu_native.inc:687", 240, True)
    add("stations.world.share_help_locked", "Only with the Any taste genre.",
        "Stations", "help", "Aviso quando a chance está bloqueada por filtro de gênero específico",
        "src/menu_native.inc:688", 80, True)

    # Dynamic Station metadata & messages from src/plugin.cpp (menu_stations, menu_stations_info, station_set, etc.)
    add("stations.meta.group_header.one", "A group of {count} station:", "Stations", "help",
        "Resumo de grupo com 1 estação", "src/plugin.cpp:3403", 64, True, "stations.meta.group_header")
    add("stations.meta.group_header.other", "A group of {count} stations:", "Stations", "help",
        "Resumo de grupo com 2 ou mais estações", "src/plugin.cpp:3403", 64, True, "stations.meta.group_header")
    add("stations.meta.group_body",
        "While it plays, the source button switches between them. To add a station or take one out, set Group on that station's page.\n\nFolder: stations\\{folder}",
        "Stations", "help", "Corpo explicativo de grupo e pasta", "src/plugin.cpp:3408", 240, True)
    add("stations.meta.place_first", "Place on the radio wheel: {place} (right after Custom)", "Stations", "help",
        "Posição 1 na roda (logo após a Custom)", "src/plugin.cpp:3410,3434", 80, True)
    add("stations.meta.place_other", "Place on the radio wheel: {place}", "Stations", "help",
        "Posição N na roda de rádios", "src/plugin.cpp:3410,3434", 60, True)
    add("stations.meta.group_logo_custom", "Logo: Custom's (put a logo.png in the group's folder)", "Stations", "help",
        "Origem do ícone do grupo quando usa o da Custom", "src/plugin.cpp:3411", 90, True)
    add("stations.meta.group_logo_own", "Logo: the group's own", "Stations", "help",
        "Origem do ícone quando o grupo tem logo.png próprio", "src/plugin.cpp:3412", 60, True)
    add("stations.meta.group_logo_first_member",
        "Logo: its first station's (put a logo.png in the group's folder for one of its own)",
        "Stations", "help", "Origem do ícone quando usa o da primeira estação do grupo", "src/plugin.cpp:3413", 110, True)
    add("stations.meta.member_body",
        "In the group {group}: while the group plays, the source button switches to it.\n\nIts place on the wheel and its world radios are the group's.\n\nFolder: stations\\{folder}",
        "Stations", "help", "Detalhes de estação dentro de um grupo", "src/plugin.cpp:3416", 240, True)
    add("stations.meta.plays_spotify", "Plays Spotify.", "Stations", "help",
        "Descrição de estação automática do Spotify", "src/plugin.cpp:3421", 60, True)
    add("stations.meta.plays_apple", "Plays Apple Music.", "Stations", "help",
        "Descrição de estação automática do Apple Music", "src/plugin.cpp:3422", 60, True)
    add("stations.meta.plays_tidal", "Plays TIDAL.", "Stations", "help",
        "Descrição de estação automática do TIDAL", "src/plugin.cpp:3423", 60, True)
    add("stations.meta.plays_media_app",
        "Plays the Media app: whatever app or browser tab Windows lists as playing.",
        "Stations", "help", "Descrição de estação de aplicativo de mídia do Windows", "src/plugin.cpp:3424", 120, True)
    add("stations.meta.tag_media_app", "Media app", "Stations", "status",
        "Sufixo de tipo para Media app", "src/plugin.cpp:3424", 24, True)
    add("stations.meta.plays_plex", "Plays from Plex: {source}", "Stations", "help",
        "Descrição de estação Plex", "src/plugin.cpp:3425", 100, True)
    add("stations.meta.plays_subsonic", "Plays from Subsonic: {source}", "Stations", "help",
        "Descrição de estação Subsonic", "src/plugin.cpp:3427", 100, True)
    add("stations.meta.plays_youtube", "Plays a YouTube link:\n{url}", "Stations", "help",
        "Descrição de estação YouTube", "src/plugin.cpp:3429", 140, True)
    add("stations.meta.plays_stream", "Plays an internet radio stream:\n{url}", "Stations", "help",
        "Descrição de estação de rádio online", "src/plugin.cpp:3430", 140, True)
    add("stations.meta.tag_stream", "Internet radio", "Stations", "status",
        "Sufixo de tipo para stream de rádio online", "src/plugin.cpp:3430", 28, True)
    add("stations.meta.plays_folder", "Plays the songs in its folder.", "Stations", "help",
        "Descrição de estação com músicas locais na pasta", "src/plugin.cpp:3431", 80, True)
    add("stations.meta.plays_empty_folder",
        "No songs in its folder yet: plays Custom's music. Add songs and restart the game.",
        "Stations", "help", "Descrição de estação com pasta ainda vazia", "src/plugin.cpp:3432", 140, True)
    add("stations.meta.tag_no_songs", "no songs yet", "Stations", "status",
        "Sufixo de estação sem músicas na pasta", "src/plugin.cpp:3432", 24, True)
    add("stations.meta.folder_line", "Folder: stations\\{folder}", "Stations", "help",
        "Linha exibindo a pasta da estação", "src/plugin.cpp:3435", 100, True)
    add("stations.meta.folder_renames_next_start", "Folder: stations\\{folder} (becomes {next} at the next start)",
        "Stations", "help", "Linha exibindo a pasta atual e o novo nome após reiniciar", "src/plugin.cpp:3435", 120, True)
    add("stations.meta.number_line", "Number: {id}", "Stations", "help",
        "Número identificador da estação", "src/plugin.cpp:3436", 40, True)
    add("stations.meta.logo_custom", "Logo: Custom's (put a logo.png in its folder)", "Stations", "help",
        "Aviso de que a estação usa o logo da Custom", "src/plugin.cpp:3437", 80, True)
    add("stations.meta.logo_own", "Logo: its own", "Stations", "help",
        "Confirmação de que a estação usa logo próprio", "src/plugin.cpp:3437", 50, True)
    add("stations.meta.made_from_source", "Made for you from a source you turned on.", "Stations", "help",
        "Nota de estação criada automaticamente a partir de uma fonte ativa", "src/plugin.cpp:3438", 90, True)
    add("stations.meta.hidden_row", "{name} (hidden)", "Stations", "action",
        "Rótulo na lista para estação oculta", "src/plugin.cpp:3446", 44, True)
    add("stations.meta.hidden_help",
        "Hidden: not on the radio wheel or in the world. Its folder, music and settings are kept.\n\nTo bring it back, select it, turn on Show on the radio wheel and restart the game.\n\nFolder: stations\\{folder}",
        "Stations", "help", "Ajuda para estação oculta", "src/plugin.cpp:3443", 260, True)
    add("stations.meta.no_room_row", "{name} (no room)", "Stations", "action",
        "Rótulo na lista para estação excedente sem vaga na roda", "src/plugin.cpp:3456", 44, True)
    add("stations.meta.no_room_help",
        "Not on the wheel or in the world: the game's radio wheel has room for {room} stations of your own, and this one comes after those (by position, then number).\n\nHide another station, give this one a lower position, or move out another station's folder, then restart the game.\n\nFolder: stations\\{folder}",
        "Stations", "help", "Ajuda para estação sem vaga na roda", "src/plugin.cpp:3450", 360, True)
    add("stations.meta.empty_title", "No stations of your own yet", "Stations", "action",
        "Linha informativa quando Múltiplas estações está ativo mas não há estações extras",
        "src/plugin.cpp:3461", 42, True)
    add("stations.meta.empty_help",
        "In Sources, turn on Spotify, Apple Music or TIDAL or add a YouTube link, or make a folder in the stations folder, then restart the game.",
        "Stations", "help", "Instrução para criar a primeira estação própria", "src/plugin.cpp:3460", 220, True)

    # Pending change bullets in menu_stations_info()
    add("stations.change.multiple_on", "Multiple stations turns on", "Stations", "status",
        "Item na lista de alterações pendentes: ativar Múltiplas estações", "src/plugin.cpp:3511", 60, True)
    add("stations.change.multiple_off", "Multiple stations turns off", "Stations", "status",
        "Item na lista de alterações pendentes: desativar Múltiplas estações", "src/plugin.cpp:3511", 60, True)
    add("stations.change.leaves_group", "{name} leaves its group", "Stations", "status",
        "Item pendente: estação sai do grupo", "src/plugin.cpp:3517", 70, True)
    add("stations.change.moves_to_group", "{name} moves to the group {group}", "Stations", "status",
        "Item pendente: estação vai para um grupo", "src/plugin.cpp:3517", 80, True)
    add("stations.change.back_on_wheel", "{name} comes back on the wheel", "Stations", "status",
        "Item pendente: estação volta para a roda", "src/plugin.cpp:3523", 70, True)
    add("stations.change.leaves_wheel", "{name} leaves the wheel", "Stations", "status",
        "Item pendente: estação sai da roda", "src/plugin.cpp:3523", 70, True)
    add("stations.change.moves_position", "{name} moves to position {pos}", "Stations", "status",
        "Item pendente: estação muda para posição fixa", "src/plugin.cpp:3524", 70, True)
    add("stations.change.auto_position", "{name} gets an automatic position", "Stations", "status",
        "Item pendente: estação passa a usar posição automática", "src/plugin.cpp:3524", 70, True)

    # Station operations feedback & validation errors (plugin.cpp)
    add("stations.msg.gone_reopen", "This station is gone. Reopen the list.", "Stations", "error",
        "Erro quando a estação não existe mais", "src/plugin.cpp:3537,3709", 64, True)
    add("stations.msg.folder_opened", "Opened the station's folder.", "Stations", "status",
        "Confirmação ao abrir a pasta de uma estação", "src/plugin.cpp:3539", 64, True)
    add("stations.msg.folder_open_error", "Could not open the station's folder.", "Stations", "error",
        "Erro ao abrir a pasta de uma estação", "src/plugin.cpp:3539", 64, True)
    add("stations.msg.group_folder_gone", "That group's folder is gone. Reopen the menu.", "Stations", "error",
        "Erro quando a pasta do grupo selecionado foi removida", "src/plugin.cpp:3615", 72, True)
    add("stations.msg.save_error", "Could not save.", "Stations", "error",
        "Erro de gravação em station.ini/group.ini", "src/plugin.cpp:3619,3692,3716", 48, True)
    add("stations.msg.save_name_error", "Could not save the name.", "Stations", "error",
        "Erro ao gravar novo nome no INI da estação", "src/plugin.cpp:3685,3760,3779", 54, True)
    add("stations.msg.group_no_change", "No change: it stays where it is.", "Stations", "status",
        "Mensagem quando o grupo selecionado já é o atual", "src/plugin.cpp:3622", 64, True)
    add("stations.msg.leaves_group_next_start", "{name} leaves the group {group} the next time the game starts.",
        "Stations", "status", "Confirmação ao tirar estação de um grupo", "src/plugin.cpp:3626", 96, True)
    add("stations.msg.moves_group_next_start", "{name} moves to the group {group} the next time the game starts.",
        "Stations", "status", "Confirmação ao mover estação para um grupo", "src/plugin.cpp:3626", 96, True)
    add("stations.msg.shuffle_on_next_song", "Shuffle on. Starts with the next song.", "Stations", "status",
        "Confirmação ao ativar Ordem aleatória na estação", "src/plugin.cpp:3695,3794", 64, True)
    add("stations.msg.shuffle_off_next_song", "Shuffle off. Starts with the next song.", "Stations", "status",
        "Confirmação ao desativar Ordem aleatória na estação", "src/plugin.cpp:3695,3794", 64, True)
    add("stations.msg.change_on_group_page", "Change this on the group's page.", "Stations", "error",
        "Aviso quando configuração pertence ao grupo e não ao membro", "src/plugin.cpp:3704", 64, True)
    add("stations.msg.world_saved_when_on_wheel", "Saved. Used when the station is on the radio wheel.",
        "Stations", "status", "Confirmação ao salvar ajuste de mundo em estação fora da roda",
        "src/plugin.cpp:3725", 80, True)
    add("stations.msg.on_wheel_now", "On the radio wheel.", "Stations", "status",
        "Estado atual: já está na roda", "src/plugin.cpp:3733", 48, True)
    add("stations.msg.off_wheel_now", "Off the radio wheel.", "Stations", "status",
        "Estado atual: já está fora da roda", "src/plugin.cpp:3733", 48, True)
    add("stations.msg.on_wheel_next_start",
        "Saved. The station comes back on the radio wheel the next time the game starts.",
        "Stations", "status", "Confirmação de retorno à roda no próximo início", "src/plugin.cpp:3734", 110, True)
    add("stations.msg.off_wheel_next_start",
        "Saved. The station leaves the radio wheel the next time the game starts. Its folder, music and settings are kept.",
        "Stations", "status", "Confirmação de saída da roda no próximo início", "src/plugin.cpp:3735", 150, True)
    add("stations.msg.position_saved", "Saved. The new order shows the next time the game starts.",
        "Stations", "status", "Confirmação ao definir posição numérica na roda", "src/plugin.cpp:3740", 90, True)
    add("stations.msg.position_auto_saved", "Saved: automatic place. Shows the next time the game starts.",
        "Stations", "status", "Confirmação ao voltar posição para automática", "src/plugin.cpp:3740", 90, True)
    add("stations.msg.not_on_wheel_now", "This station is not on the radio wheel now.", "Stations", "error",
        "Erro ao editar opção ao vivo em estação fora da roda", "src/plugin.cpp:3742", 72, True)
    add("stations.msg.saved_reopen_wheel", "Saved. Reopen the radio wheel to see the new name.",
        "Stations", "status", "Confirmação após renomear estação ou grupo", "src/plugin.cpp:3764,3788", 80, True)
    add("stations.msg.saved_reopen_and_folder",
        "Saved. Reopen the radio wheel to see the new name. The folder gets the new name the next time the game starts.",
        "Stations", "status", "Confirmação após renomear estação cuja pasta mudará no próximo início",
        "src/plugin.cpp:3787", 150, True)

    # Station / Group name validation errors
    add("stations.err.enter_station_name", "Enter a station name.", "Stations", "error",
        "Erro quando o nome da estação está em branco", "src/plugin.cpp:2016,3679,3747; src/menu_ui.cpp:832", 54, True)
    add("stations.err.enter_group_name", "Enter a group name.", "Stations", "error",
        "Erro quando o nome do grupo está em branco", "src/plugin.cpp:3593", 54, True)
    add("stations.err.max_40_chars", "Keep the name to 40 characters or fewer.", "Stations", "error",
        "Erro quando o nome ultrapassa 40 caracteres", "src/plugin.cpp:2019", 64, True)
    add("stations.err.control_chars_station", "Station names can't contain control characters.", "Stations", "error",
        "Erro de caractere de controle em nome de estação", "src/plugin.cpp:2022", 72, True)
    add("stations.err.control_chars_group", "Group names can't contain control characters.", "Stations", "error",
        "Erro de caractere de controle em nome de grupo", "src/plugin.cpp:3593", 72, True)
    add("stations.err.invalid_chars_station", "Station names can't contain {chars}. Remove them and save again.",
        "Stations", "error", "Erro de caracteres proibidos pelo Windows no nome da estação",
        "src/plugin.cpp:2025", 96, True)
    add("stations.err.invalid_chars_group", "Group names can't contain {chars}. Remove them and save again.",
        "Stations", "error", "Erro de caracteres proibidos pelo Windows no nome do grupo",
        "src/plugin.cpp:3593", 96, True)
    add("stations.err.trailing_dot_space_station", "A station name can't end with a dot or a space.",
        "Stations", "error", "Erro quando nome da estação termina com ponto ou espaço", "src/plugin.cpp:2026", 76, True)
    add("stations.err.trailing_dot_space_group", "A group name can't end with a dot or a space.",
        "Stations", "error", "Erro quando nome do grupo termina com ponto ou espaço", "src/plugin.cpp:3593", 76, True)
    add("stations.err.reserved_windows_name", "Windows keeps the name {name} for itself. Choose another name.",
        "Stations", "error", "Erro quando o nome é reservado pelo Windows (CON, PRN, AUX...)",
        "src/plugin.cpp:2033", 86, True)
    add("stations.err.member_duplicate", "Another station in this group is already called {name}. Choose another name.",
        "Stations", "error", "Erro de nome duplicado dentro do mesmo grupo", "src/plugin.cpp:3684", 96, True)
    add("stations.err.custom_taken", "Custom is already called {name}. Choose another name.",
        "Stations", "error", "Erro quando o nome colide com o nome atual da Custom", "src/plugin.cpp:3752", 84, True)
    add("stations.err.station_duplicate", "Another station is already called {name}. Choose another name.",
        "Stations", "error", "Erro quando outra estação já usa esse nome", "src/plugin.cpp:3754", 84, True)
    add("stations.err.folder_duplicate", "Another folder in stations is already called {name}. Choose another name.",
        "Stations", "error", "Erro quando já existe pasta com esse nome em stations", "src/plugin.cpp:3777", 92, True)

    # Groups management in Advanced (connected to Stations flow — included in M2 Pilot)
    add("stations.groups.section", "Groups", "Stations", "section",
        "Cabeçalho da seção Grupos na aba Avançado", "src/menu_native.inc:341", 28, True)
    add("stations.groups.advanced_row.one", "{name} ({count} station)", "Stations", "action",
        "Linha de grupo com 1 estação na aba Avançado",
        "src/menu_native.inc:341", 44, True, "stations.groups.advanced_row")
    add("stations.groups.advanced_row.other", "{name} ({count} stations)", "Stations", "action",
        "Linha de grupo com 0 ou 2+ estações na aba Avançado",
        "src/menu_native.inc:341", 44, True, "stations.groups.advanced_row")
    add("stations.groups.new_action", "New group...", "Stations", "action",
        "Ação para criar um novo grupo de estações", "src/menu_native.inc:344", 32, True)
    add("stations.groups.new_help",
        "Type a name for the new group. Its folder is made in the stations folder.\n\nThen open each station you want in it (Stations tab), set Group to the new group, and restart the game.",
        "Stations", "help", "Ajuda para criar novo grupo", "src/menu_native.inc:345", 260, True)
    add("stations.groups.how_action", "How to make a group", "Stations", "action",
        "Explicação de como criar e organizar um grupo", "src/menu_native.inc:348", 36, True)
    add("stations.groups.how_help",
        "A group holds several stations in one place on the radio wheel. While it plays, the source button switches between them.\n\nIn the menu: New group, then set Group on each station's page (Stations tab), and restart the game.\n\nBy hand: in the stations folder, make a folder with an empty file called group.ini in it, move station folders into it, and restart the game.\n\nLogo: a logo.png in the group's folder, or else its first station's.\nEach station keeps its own name, volume and shuffle.\n\nNeeds Multiple stations on (Stations tab). Select to open the stations folder.",
        "Stations", "help", "Guia completo sobre grupos de estações", "src/menu_native.inc:349", 640, True)
    add("stations.groups.field_label", "Group name", "Stations", "label",
        "Título do editor ao digitar o nome de um novo grupo", "src/menu_native.inc:115", 32, True)
    add("stations.groups.field_desc", "The group's name on the radio wheel. Its folder gets the same name.",
        "Stations", "description", "Descrição do campo Nome do grupo", "src/menu_native.inc:116", 96, True)
    add("stations.groups.folder_exists",
        "There is already a folder called {name} in the stations folder. Choose another name.",
        "Stations", "error", "Erro quando a pasta do novo grupo já existe", "src/plugin.cpp:3601", 100, True)
    add("stations.groups.mkdir_error", "Could not make the group's folder.", "Stations", "error",
        "Erro ao criar diretório do grupo", "src/plugin.cpp:3602", 64, True)
    add("stations.groups.ini_error", "Could not make the group's group.ini.", "Stations", "error",
        "Erro ao criar group.ini", "src/plugin.cpp:3605", 64, True)
    add("stations.groups.made_msg",
        "Made the group {name}. Now set Group on its stations' pages and restart the game.",
        "Stations", "status", "Confirmação após criar um grupo novo", "src/plugin.cpp:3608", 110, True)

    # Startup station/group folder rename & move notices shown on entering a vehicle (plugin.cpp)
    add("stations.startup.rename_exists",
        "Couldn't rename the folder {from} to {to}: another folder already has that name. Rename or move one of them.",
        "Stations", "error", "Aviso ao entrar no carro quando renomeação de pasta colide com pasta existente",
        "src/plugin.cpp:2069", 150, True)
    add("stations.startup.rename_busy",
        "Couldn't rename the folder {from} to {to} (it's open somewhere). It will try again next time.",
        "Stations", "error", "Aviso ao entrar no carro quando a pasta da estação estava aberta em outro programa",
        "src/plugin.cpp:2081", 140, True)
    add("stations.startup.rename_retry",
        "Couldn't rename the folder {from} to {to}. It will try again next time.",
        "Stations", "error", "Aviso ao entrar no carro quando renomeação de pasta falhou por outro motivo",
        "src/plugin.cpp:2081", 120, True)
    add("stations.startup.move_out_group_gone",
        "Couldn't move {folder} out of the group {group}: that group's folder is gone.",
        "Stations", "error", "Aviso quando pasta do grupo de origem não existe mais",
        "src/plugin.cpp:2124", 130, True)
    add("stations.startup.move_in_group_gone",
        "Couldn't move {folder} into the group {group}: that group's folder is gone.",
        "Stations", "error", "Aviso quando pasta do grupo de destino não existe mais",
        "src/plugin.cpp:2124", 130, True)
    add("stations.startup.move_out_exists",
        "Couldn't move {folder} out of the group {group}: a folder there already has that name. Rename one of them.",
        "Stations", "error", "Aviso quando já existe pasta com mesmo nome fora do grupo",
        "src/plugin.cpp:2131", 150, True)
    add("stations.startup.move_in_exists",
        "Couldn't move {folder} into the group {group}: a folder there already has that name. Rename one of them.",
        "Stations", "error", "Aviso quando já existe pasta com mesmo nome dentro do grupo",
        "src/plugin.cpp:2131", 150, True)
    add("stations.startup.move_out_busy",
        "Couldn't move {folder} out of the group {group} (it's open somewhere). It will try again next time.",
        "Stations", "error", "Aviso ao tirar pasta do grupo quando ela está em uso",
        "src/plugin.cpp:2140", 145, True)
    add("stations.startup.move_in_busy",
        "Couldn't move {folder} into the group {group} (it's open somewhere). It will try again next time.",
        "Stations", "error", "Aviso ao mover pasta para o grupo quando ela está em uso",
        "src/plugin.cpp:2140", 145, True)
    add("stations.startup.move_out_retry",
        "Couldn't move {folder} out of the group {group}. It will try again next time.",
        "Stations", "error", "Aviso ao tirar pasta do grupo quando falha será tentada novamente",
        "src/plugin.cpp:2140", 130, True)
    add("stations.startup.move_in_retry",
        "Couldn't move {folder} into the group {group}. It will try again next time.",
        "Stations", "error", "Aviso ao mover pasta para o grupo quando falha será tentada novamente",
        "src/plugin.cpp:2140", 130, True)

    # Genre choices used in Stations -> World radios... subpage (and World tab)
    genre_tokens = [
        ("modern_hip_hop", "Modern hip-hop"), ("classic_hip_hop", "Classic hip-hop"),
        ("latin_hip_hop", "Latin hip-hop"), ("grime", "Grime"), ("hip_hop", "Hip-hop"),
        ("eighties_pop", "Eighties pop"), ("synth_pop", "Synth pop"), ("pop_rnb", "Pop R&B"),
        ("pop_ballads", "Pop ballads"), ("pop", "Pop"), ("classic_rock", "Classic rock"),
        ("modern_rock", "Modern rock"), ("punk", "Punk"), ("surf", "Surf"),
        ("rock_ballads", "Rock ballads"), ("rock", "Rock"), ("club_edm", "Club EDM"),
        ("club_house", "Club house"), ("club_techno", "Club techno"), ("latin_dance", "Latin dance"),
        ("dance", "Dance"), ("latin_pop", "Latin pop"), ("latin_classic_pop", "Latin classic pop"),
        ("latin_modern_pop", "Latin modern pop"), ("mexican", "Mexican"), ("latin", "Latin"),
        ("country_classic", "Country classic"), ("country_modern", "Country modern"),
        ("country", "Country"), ("reggae_classic", "Reggae classic"),
        ("reggae_modern", "Reggae modern"), ("reggae", "Reggae"),
        ("smooth_jazz", "Smooth jazz"), ("jazz", "Jazz"), ("soul", "Soul"),
        ("funk", "Funk"), ("motown", "Motown"), ("blues", "Blues"),
        ("left_wing_talk", "Left wing talk"), ("right_wing_talk", "Right wing talk"),
        ("talk_radio", "Talk radio"), ("club_hiphop_classic", "Club hip-hop classic"),
        ("club_hiphop_modern", "Club hip-hop modern"), ("club_rock_classic", "Club rock classic"),
        ("haitian", "Haitian"), ("eighties", "Eighties"), ("ballads", "Ballads"),
        ("classical", "Classical"), ("meditation", "Meditation"), ("all", "All"),
        ("metal", "Metal"), ("nu_metal", "Nu metal"), ("thrash_metal", "Thrash metal"),
        ("club_dance", "Club dance"), ("club_pop", "Club pop"),
        ("club_latin_dance", "Club latin dance"),
    ]
    for g_tok, g_en in genre_tokens:
        add(f"choices.genre.{g_tok}", g_en, "World", "choice_value",
            f"Gênero musical '{g_tok}' usado no filtro de mundo da Custom e de cada estação",
            "src/menu_ui.cpp:301; src/menu_native.inc:681", 32, True)

    # 5. Common & Editor / Name Draft / Confirmation strings used by Stations (M2 Pilot = True)
    add("common.on", "On", "Editor", "choice_value",
        "Valor booleano Ligado", "src/menu_ui.cpp:358", 16, True)
    add("common.off", "Off", "Editor", "choice_value",
        "Valor booleano Desligado", "src/menu_ui.cpp:358", 16, True)
    add("common.empty", "(empty)", "Editor", "choice_value",
        "Indicador de texto vazio no rascunho/valor", "src/menu_ui.cpp:353; src/menu_native.inc:874", 18, True)
    add("common.unassigned", "Unassigned", "Editor", "choice_value",
        "Indicador de atalho sem tecla ou botão atribuído", "src/menu_ui.cpp:353", 22, True)
    add("common.saved", "Saved.", "Editor", "status",
        "Confirmação curta de salvamento", "src/menu_ui.cpp:842; src/plugin.cpp:3688", 24, True)
    add("common.no_changes", "No changes.", "Editor", "status",
        "Aviso quando o valor salvo é idêntico ao anterior", "src/menu_ui.cpp:844; src/plugin.cpp:3680,3748", 28, True)
    add("common.save", "Save", "Editor", "action",
        "Ação Salvar", "src/menu_ui.cpp:568", 20, True)
    add("common.cancel", "Cancel", "Editor", "action",
        "Ação Cancelar", "src/menu_native.inc:881,889; src/menu_ui.cpp:587", 20, True)
    add("common.clear", "Clear", "Editor", "action",
        "Ação Limpar texto no editor e seletor de caracteres", "src/menu_ui.cpp:47; src/menu_native.inc:880", 20, True)
    add("common.space", "Space", "Editor", "choice_value",
        "Nome do caractere espaço no seletor para controle", "src/menu_ui.cpp:46", 20, True)
    add("common.backspace", "Backspace", "Editor", "choice_value",
        "Ação apagar caractere no seletor para controle", "src/menu_ui.cpp:48", 20, True)
    add("common.load_error", "Could not load your settings. Close and reopen this menu.", "Editor", "error",
        "Erro ao ler radio.ini ao abrir o menu", "src/menu_ui.cpp:483; src/menu_native.inc:321", 84, True)
    add("common.settings_unavailable", "Settings unavailable.", "Editor", "error",
        "Erro interno quando callback de salvamento não está disponível", "src/menu_native.inc:539,928,934", 48, True)
    add("common.default_value", "Default: {value}", "Editor", "help",
        "Linha indicando o valor padrão de uma opção na tela nativa", "src/menu_native.inc:483", 64, True)

    add("editor.name.enter_prompt", "Enter a name", "Editor", "action",
        "Rótulo do botão Salvar enquanto o rascunho de nome está vazio", "src/menu_native.inc:875", 28, True)
    add("editor.name.save_value", "Save: {value}", "Editor", "action",
        "Rótulo do botão Salvar exibindo o novo nome/valor digitado", "src/menu_native.inc:875,888", 48, True)
    add("editor.name.character_picker", "Character: {char}", "Editor", "choice",
        "Seletor de caracteres para digitação usando controle", "src/menu_native.inc:877,900", 34, True)
    add("editor.name.insert_char", "Insert character", "Editor", "action",
        "Insere o caractere escolhido no seletor", "src/menu_native.inc:878,902", 32, True)
    add("editor.name.paste_name", "Paste name", "Editor", "action",
        "Cola texto da área de transferência como nome da estação/grupo", "src/menu_native.inc:879", 28, True)
    add("editor.name.detail",
        "Type a new name, paste one, or pick characters with Character and Insert character.\n\nEnter: Save\nEsc: Cancel\nBackspace: Delete a character\n\nNew name: {draft}\nCurrent: {current}\nDefault: {default}",
        "Editor", "help", "Painel completo de instruções do editor de nome (teclado e controle)",
        "src/menu_native.inc:873", 320, True)
    add("editor.err.copy_one_line", "Copy one line of text first.", "Editor", "error",
        "Erro ao tentar colar área de transferência vazia ou multilinha na tela nativa",
        "src/menu_native.inc:921", 64, True)
    add("editor.err.single_line_1024", "Enter a single line of up to 1024 bytes.", "Editor", "error",
        "Erro ao digitar texto acima do limite de 1024 bytes", "src/menu_ui.cpp:789", 64, True)
    add("editor.exit.section", "Exit Game?", "Pause", "dialog",
        "Título da confirmação para sair do jogo", "src/menu_native.inc:771; src/menu_ui.cpp:959", 28, True)
    add("editor.exit.warning", "Unsaved progress may be lost.", "Pause", "help",
        "Aviso exibido na confirmação de saída do jogo", "src/menu_ui.cpp:37", 64, True)
    add("editor.exit.unavailable", "Exit Game is unavailable.", "Pause", "error",
        "Mensagem quando sair do jogo não está disponível", "src/menu_ui.cpp:39", 48, True)
    add("editor.exit.requested", "Exit requested.", "Pause", "status",
        "Confirmação após solicitar fechamento do jogo", "src/menu_ui.cpp:41", 40, True)

    # Drawn surface prompts (M2 Pilot = True so keyboard/controller footer prompts match)
    add("prompts.navigate", "Navigate", "Pause", "prompt",
        "Legenda de navegação no rodapé do menu desenhado", "src/menu_draw.hpp:94", 20, True)
    add("prompts.select", "Select", "Pause", "prompt",
        "Legenda de seleção no rodapé do menu desenhado", "src/menu_draw.hpp:91,95", 20, True)
    add("prompts.back", "Back", "Pause", "prompt",
        "Legenda de retorno no rodapé do menu desenhado", "src/menu_draw.hpp:96", 18, True)
    add("prompts.cancel", "Cancel", "Pause", "prompt",
        "Legenda de cancelamento no rodapé do menu desenhado", "src/menu_draw.hpp:92", 18, True)
    add("prompts.move_focus", "Move focus", "Pause", "prompt",
        "Legenda para mover foco na entrada de texto", "src/menu_draw.hpp:90", 22, True)
    add("prompts.stop_recording", "Stop recording", "Pause", "prompt",
        "Legenda para interromper gravação de atalho", "src/menu_draw.hpp:86,88", 24, True)
    add("prompts.switch_tabs", "Switch tabs", "Pause", "prompt",
        "Legenda da tecla Tab para alternar abas", "src/menu_draw.hpp:100", 22, True)
    add("prompts.restore_default", "Restore default", "Pause", "prompt",
        "Legenda para restaurar valor padrão", "src/menu_draw.hpp:110,111", 24, True)

    # 6. Remaining M3 Screens (Sources, Playback, World, Appearance, Controls, Advanced, HUD)
    # Sources library & Your sources
    add("sources.section.library", "Library", "Sources", "section",
        "Seção Biblioteca na aba Fontes", "src/menu_native.inc:327", 28, False)
    add("sources.files.open", "Local Files", "Sources", "action",
        "Abre a lista de arquivos locais de música", "src/menu_native.inc:327; src/menu_ui.cpp:542", 32, False)
    add("sources.files.open_help", "Browse your songs, open the music folder or remove a song from your library.",
        "Sources", "help", "Ajuda de Arquivos locais na tela nativa", "src/menu_native.inc:327", 140, False)
    add("sources.links.open", "YouTube Links", "Sources", "action",
        "Abre a lista de links do YouTube / SoundCloud", "src/menu_native.inc:328; src/menu_ui.cpp:543", 32, False)
    add("sources.links.youtube_access",
        "Videos and playlists must be public or unlisted. Private links won't play.",
        "Sources", "help", "Aviso sobre visibilidade de vídeos e playlists", "src/menu_ui.cpp:11", 120, False)
    add("sources.your_sources.open", "Your sources", "Sources", "action",
        "Abre a subpágina Suas fontes", "src/menu_native.inc:330", 32, False)
    add("sources.your_sources.return", "Return to Music sources", "Sources", "action",
        "Volta da subpágina Suas fontes para Fontes", "src/menu_native.inc:759", 36, False)
    add("sources.your_sources.empty", "No sources yet", "Sources", "status",
        "Indicador quando não há fontes cadastradas", "src/menu_native.inc:763", 32, False)
    add("sources.files.open_folder", "Open music folder", "Sources", "action",
        "Abre a pasta music no Explorer", "src/menu_native.inc:783", 32, False)
    add("sources.links.add_copied", "Add copied link", "Sources", "action",
        "Adiciona link copiado da área de transferência", "src/menu_native.inc:782", 32, False)
    add("sources.common.refresh_list", "Refresh list", "Sources", "action",
        "Atualiza a lista de músicas ou links", "src/menu_native.inc:784", 28, False)

    # Named choices (World, Appearance, Controls, Playback, Advanced)
    add("choices.automatic", "Automatic", "Controls", "choice_value",
        "Opção Automático", "src/menu_ui.cpp:307", 24, False)
    add("choices.any_taste", "Any taste", "World", "choice_value",
        "Filtro de gênero: qualquer gosto", "src/menu_ui.cpp:360", 24, True)
    add("choices.per_track", "Per track", "Advanced", "choice_value",
        "Modo de nivelamento por faixa", "src/menu_ui.cpp:317", 24, False)
    add("choices.per_album", "Per album", "Advanced", "choice_value",
        "Modo de nivelamento por álbum", "src/menu_ui.cpp:319", 24, False)
    add("choices.desktop_app", "Desktop app", "Advanced", "choice_value",
        "Player aplicativo desktop", "src/menu_ui.cpp:313", 24, False)
    add("choices.web_player", "Web player", "Advanced", "choice_value",
        "Player navegador web", "src/menu_ui.cpp:315", 24, False)
    add("choices.app_window", "App window", "Advanced", "choice_value",
        "Leitura direta da janela do aplicativo", "src/menu_ui.cpp:316", 24, False)
    add("choices.wheel_cover.no_logo", "Stations without a logo", "Appearance", "choice_value",
        "Capa na roda apenas em estações sem logo próprio", "src/menu_ui.cpp:337", 34, False)
    add("choices.wheel_cover.every", "Every station", "Appearance", "choice_value",
        "Capa na roda em todas as estações", "src/menu_ui.cpp:338", 28, False)
    add("choices.now_playing.changes", "On radio changes", "Appearance", "choice_value",
        "Exibir cartão Tocando agora ao trocar estação/música", "src/menu_ui.cpp:342", 28, False)
    add("choices.now_playing.every_song", "Every song", "Appearance", "choice_value",
        "Exibir cartão Tocando agora a cada música", "src/menu_ui.cpp:343", 24, False)
    add("choices.soloist.limit", "Limit", "Advanced", "choice_value",
        "Modo de volume Soloist: Limitar", "src/menu_ui.cpp:351", 20, False)
    add("choices.soloist.unmanaged", "Unmanaged", "Advanced", "choice_value",
        "Modo de volume Soloist: Não gerenciado", "src/menu_ui.cpp:349", 24, False)
    add("choices.soloist.fixed", "Fixed", "Advanced", "choice_value",
        "Modo de volume Soloist: Fixo", "src/menu_ui.cpp:350", 20, False)

    # HUD overlay headings, actions & notices (M3)
    add("hud.now_playing.heading", "NOW PLAYING", "HUD", "hud_heading",
        "Cabeçalho do cartão Tocando agora no HUD", "src/radio_hud.hpp:312", 24, False)
    add("hud.controls.custom_title", "CUSTOM RADIO CONTROLS", "HUD", "hud_heading",
        "Título da caixa de comandos quando sintonizado na Custom ou estação própria",
        "src/plugin.cpp:5063", 32, False)
    add("hud.controls.radio_title", "RADIO CONTROLS", "HUD", "hud_heading",
        "Título da caixa de comandos em estação original do jogo", "src/plugin.cpp:5063", 28, False)
    add("hud.source.prefix", "Source: {name}", "HUD", "hud_notice",
        "Aviso rápido ao alternar a fonte musical ativa", "src/plugin.cpp:5055", 48, False)
    add("hud.action.play_pause", "Play / pause", "HUD", "prompt",
        "Ação Tocar / pausar na caixa de controles da roda", "src/plugin.cpp:2781", 28, False)
    add("hud.action.repeat_song", "Repeat song", "HUD", "prompt",
        "Ação Repetir música na caixa de controles da roda", "src/plugin.cpp:2786", 28, False)
    add("hud.action.next_song", "Next song", "HUD", "prompt",
        "Ação Próxima música na caixa de controles da roda", "src/plugin.cpp:2787", 28, False)
    add("hud.action.prev_song", "Previous song", "HUD", "prompt",
        "Ação Música anterior na caixa de controles da roda", "src/plugin.cpp:2788", 28, False)
    add("hud.action.seek_forward", "Seek forward", "HUD", "prompt",
        "Ação Avançar na faixa na caixa de controles da roda", "src/plugin.cpp:2789", 28, False)
    add("hud.action.seek_back", "Seek back", "HUD", "prompt",
        "Ação Retroceder na faixa na caixa de controles da roda", "src/plugin.cpp:2790", 28, False)
    add("hud.action.volume_up", "Volume up", "HUD", "prompt",
        "Ação Aumentar volume na caixa de controles da roda", "src/plugin.cpp:2793", 28, False)
    add("hud.action.volume_down", "Volume down", "HUD", "prompt",
        "Ação Diminuir volume na caixa de controles da roda", "src/plugin.cpp:2794", 28, False)
    add("hud.action.next_source", "Next source", "HUD", "prompt",
        "Ação Próxima fonte na caixa de controles da roda", "src/plugin.cpp:2796", 28, False)
    add("hud.action.prev_source", "Previous source", "HUD", "prompt",
        "Ação Fonte anterior na caixa de controles da roda", "src/plugin.cpp:2797", 28, False)
    add("hud.action.toggle_shuffle", "Toggle shuffle", "HUD", "prompt",
        "Ação Alternar ordem aleatória na caixa de controles da roda", "src/plugin.cpp:2803", 28, False)
    add("hud.action.toggle_custom", "Toggle Custom Radio", "HUD", "prompt",
        "Ação Ligar/desligar Custom Radio na caixa de controles", "src/plugin.cpp:2805", 30, False)
    add("hud.note.added_to_custom.one", "Added to Custom: {name} ({count} song)", "HUD", "hud_notice",
        "Notificação ao adicionar fonte com 1 música na Custom",
        "src/plugin.cpp:3212", 72, False, "hud.note.added_to_custom")
    add("hud.note.added_to_custom.other", "Added to Custom: {name} ({count} songs)", "HUD", "hud_notice",
        "Notificação ao adicionar fonte com 0 ou 2+ músicas na Custom",
        "src/plugin.cpp:3212", 72, False, "hud.note.added_to_custom")
    add("hud.note.repeat.off", "Repeat off", "HUD", "hud_notice",
        "Aviso de repetição desativada", "src/plugin.cpp:2608", 36, False)
    add("hud.note.repeat.zero", "Repeating this song", "HUD", "hud_notice",
        "Aviso de repetição contínua (0 = até parar)", "src/plugin.cpp:2609", 44, False, "hud.note.repeat")
    add("hud.note.repeat.one", "This song plays once more", "HUD", "hud_notice",
        "Aviso de repetir mais 1 vez", "src/plugin.cpp:2610", 44, False, "hud.note.repeat")
    add("hud.note.repeat.other", "This song plays {count} more times", "HUD", "hud_notice",
        "Aviso de repetir mais N vezes", "src/plugin.cpp:2611", 48, False, "hud.note.repeat")

    # Native UI section headers, common hints & lock reasons (M4)
    native_entries = [
        ("native.section.spotify_cars", "Spotify in cars", "Playback", "section", "Seção Spotify no carro", 32),
        ("native.section.spotify_fades", "Spotify fades", "Playback", "section", "Seção Fades do Spotify", 32),
        ("native.section.ctrl_wheel", "Controller - Radio wheel", "Controls", "section", "Seção Controle - Roda de rádios", 36),
        ("native.section.kb_shortcuts", "Keyboard shortcuts", "Controls", "section", "Seção Atalhos de teclado", 32),
        ("native.section.ctrl_anytime", "Controller - Anytime", "Advanced", "section", "Seção Controle - Sempre ativo", 32),
        ("native.section.preset", "Preset", "Controls", "section", "Seção Predefinição", 24),
        ("native.section.audio", "Audio", "Advanced", "section", "Seção Áudio", 24),
        ("native.section.game", "Game", "Advanced", "section", "Seção Jogo", 24),
        ("native.hint.world_next_station", "Applies the next time a station is chosen.", "World", "help", "Aviso de aplicação de gênero", 72),
        ("native.hint.custom_text_off", "Custom station text is off. The wheel will keep its original text.", "Appearance", "help", "Aviso de texto original", 96),
        ("native.hint.assign_button_only", "Assign the button only, not the one that opens the wheel.", "Controls", "help", "Dica de atalho na roda", 84),
        ("native.hint.works_no_wheel", "Works without opening the wheel.", "Controls", "help", "Dica de atalho global", 64),
        ("native.hint.wheel_shortcut", "Wheel shortcut: {button}", "Controls", "help", "Mostra botão correspondente na roda", 48),
        ("native.hint.restart_preset", "Restart the game after choosing a preset. Until then your current controls stay active.", "Controls", "help", "Aviso de reinício ao trocar preset", 120),
        ("native.hint.restart_change", "Restart the game for this change to take effect.", "Editor", "help", "Aviso genérico de reinício", 72),
        ("native.hint.exit_confirm", "Exit the game after confirmation.", "Pause", "help", "Descrição da linha Sair do jogo", 64),
        ("native.lock.preset_custom", "Set Controls preset to Custom to change this.", "Controls", "help", "Aviso de preset bloqueando atalho", 72),
        ("native.lock.wheel_volume", "Turn on \"Wheel volume controls\" first.", "Controls", "help", "Aviso de dependência de volume na roda", 72),
        ("native.lock.even_volume", "Turn on \"Even out song volume\" in Playback.", "Advanced", "help", "Aviso de dependência de nivelamento", 72),
        ("native.lock.wheel_mode", "Available in radio wheel mode.", "Playback", "help", "Aviso de dependência de modo roda", 64),
        ("native.lock.spotify_sources", "Turn on Spotify in Sources.", "Playback", "help", "Aviso de dependência do Spotify", 64),
        ("native.lock.audio_starting", "Game audio is starting. Reopen Settings in a moment.", "Playback", "help", "Aviso de áudio iniciando", 84),
        ("native.lock.outside_first", "Turn on outside playback first.", "Playback", "help", "Aviso de dependência de áudio externo", 64),
        ("native.lock.spotify_player", "Set Player to Automatic or Desktop app.", "Advanced", "help", "Aviso de player Spotify", 72),
        ("native.lock.yt_cache", "Turn on the cache first: set Cache size above 0.", "Advanced", "help", "Aviso de cache YouTube", 72),
        ("native.lock.yt_preload_songs", "Set Preload to Songs first.", "Advanced", "help", "Aviso de pré-carga por músicas", 64),
        ("native.lock.yt_preload_size", "Set Preload to Size first.", "Advanced", "help", "Aviso de pré-carga por tamanho", 64),
        ("native.lock.apple_sources", "Turn on Apple Music in Sources.", "Advanced", "help", "Aviso de dependência Apple Music", 64),
        ("native.lock.apple_player", "Set Player to Automatic, Desktop app or App window.", "Advanced", "help", "Aviso de player Apple Music", 84),
        ("native.lock.radio_off_active", "Custom Radio already plays when the car radio is off.", "Controls", "help", "Aviso de modo rádio desligado", 84),
        ("native.lock.game_audio_only", "Only available when music plays through the game.", "Playback", "help", "Aviso de áudio integrado", 84),
        ("native.lock.world_any_taste", "Set the genre filter to Any taste first.", "World", "help", "Aviso de filtro Qualquer gosto", 72),
        ("native.lock.spotify_no_audio", "The game could not get audio from the Spotify app.", "Advanced", "help", "Aviso de falha de captura Spotify", 84),
        ("native.lock.apple_no_audio", "The game could not get audio from the Apple Music app.", "Advanced", "help", "Aviso de falha de captura Apple Music", 84),
    ]
    for key, en, scr, role, ctx, max_c in native_entries:
        add(key, en, scr, role, ctx, "src/menu_native.inc", max_c, False)

    # Verify uniqueness of keys
    seen: set[str] = set()
    for e in entries:
        assert e["key"] not in seen, f"Duplicate inventory key: {e['key']}"
        seen.add(e["key"])

    return entries, ini_fields


def serialize_jsonl(entries: list[dict]) -> str:
    return "\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in entries) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify inventory_en.jsonl is up to date")
    args = ap.parse_args()

    entries, ini_fields = build_inventory()
    expected_jsonl = serialize_jsonl(entries)
    excluded_doc = {
        "comment": "32 Tier::ini settings in src/menu_catalog.inc intentionally excluded from UI translation (persisted INI-only parameters).",
        "count": len(ini_fields),
        "keys": [f["key"] for f in ini_fields],
    }
    expected_excluded = json.dumps(excluded_doc, ensure_ascii=False, indent=2) + "\n"

    if args.check:
        if not INVENTORY_PATH.exists() or INVENTORY_PATH.read_text(encoding="utf-8") != expected_jsonl:
            print("FAIL: tools/i18n/inventory_en.jsonl is missing or out of date.", file=sys.stderr)
            return 1
        if not INI_EXCLUDED_PATH.exists() or INI_EXCLUDED_PATH.read_text(encoding="utf-8") != expected_excluded:
            print("FAIL: tools/i18n/excluded_ini_only.json is missing or out of date.", file=sys.stderr)
            return 1
        pilot_count = sum(1 for e in entries if e["pilot"])
        print(f"PASS inventory check: {len(entries)} UI keys ({pilot_count} pilot), {len(ini_fields)} INI-only excluded.")
        return 0

    INVENTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    INVENTORY_PATH.write_text(expected_jsonl, encoding="utf-8", newline="\n")
    INI_EXCLUDED_PATH.write_text(expected_excluded, encoding="utf-8", newline="\n")
    pilot_count = sum(1 for e in entries if e["pilot"])
    print(f"Generated {INVENTORY_PATH.relative_to(ROOT)}: {len(entries)} UI keys ({pilot_count} pilot), {len(ini_fields)} INI-only excluded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

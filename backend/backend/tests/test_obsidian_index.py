from pathlib import Path

from app.services.obsidian_index import build_incremental, search, stats


def test_incremental_fts_index(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "党章学习.md").write_text(
        "# 党员义务\n党员应当认真学习党的理论知识。\n" * 5,
        encoding="utf-8",
    )
    index = tmp_path / "knowledge.db"

    first = build_incremental(str(vault), str(index))
    assert first["added"] == 1
    assert stats(str(index))["files"] == 1
    assert search(str(index), ["党员义务"], top_k=3)[0].title == "党章学习"

    second = build_incremental(str(vault), str(index))
    assert second["unchanged"] == 1
    assert second["updated"] == 0

    (vault / "党章学习.md").unlink()
    third = build_incremental(str(vault), str(index))
    assert third["removed"] == 1
    assert stats(str(index))["files"] == 0


def test_continuous_chinese_substring(tmp_path: Path):
    vault = tmp_path / 'vault'
    vault.mkdir()
    (vault / 'source.md').write_text('# 工作要求\n认真落实发展党员工作细则，强化培养教育。\n' * 4, encoding='utf-8')
    index = tmp_path / 'index.db'
    build_incremental(str(vault), str(index))
    assert search(str(index), ['发展党员'])[0].path == 'source.md'
    assert search(str(index), ['培养'])[0].path == 'source.md'
    assert not search(str(index), ["不存在' OR 1=1 --"])


def test_chinese_phrase_precedes_generic_tokens(tmp_path: Path, monkeypatch):
    from app.services import obsidian_kb
    vault = tmp_path / 'vault'
    vault.mkdir()
    (vault / 'new.md').write_text('# 河南党员教育\n为党员教育培训注入数智力量。\n' * 4, encoding='utf-8')
    (vault / 'old.md').write_text('# 力量\n力量\n力量\n力量\n' * 4, encoding='utf-8')
    index = tmp_path / 'index.db'
    build_incremental(str(vault), str(index))
    monkeypatch.setattr(obsidian_kb.settings, 'obsidian_index_path', str(index))
    monkeypatch.setattr(obsidian_kb.settings, 'obsidian_auto_index', True)
    result = obsidian_kb.search('数智力量', keywords=['力量'])
    assert result and all('数智力量' in row.content for row in result)

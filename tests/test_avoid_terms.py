import pytest
from editkit import avoid, schemas


def test_terms_and_matching():
    proj = {"version": 1, "brief": "北陸五日", "avoid_terms": [{"term": "青山旅行社", "aliases": ["Aoyama"], "why": "不提公司名"}, "王小明"]}
    schemas.validate(proj, "project")
    terms = avoid.terms_of(proj)
    hits = avoid.find({"title": "北陸五日 和王 小明", "desc": "thanks to AOYAMA travel", "tags": "賞楓"}, terms)
    assert {(h["where"], h["term"]) for h in hits} == {("title", "王小明"), ("desc", "青山旅行社")}
    assert "不提公司名" in avoid.describe(hits)[1]


def test_simplified_spelling_is_caught_when_opencc_is_installed():
    pytest.importorskip("opencc")
    hits = avoid.find({"zh-Hans": "东海旅游北陆五日游"}, avoid.terms_of({"avoid_terms": ["東海旅遊"]}))
    assert hits and hits[0]["term"] == "東海旅遊"


def test_no_project_means_no_terms(tmp_path):
    assert avoid.load(tmp_path) == []

"""Tests for the in-memory / on-disk data cache (DataCache)."""
from __future__ import annotations


def test_cache_put_get(tmp_path):
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=3600, cache_file=str(tmp_path / "cache.json"))
    cache.put("key1", {"value": 42})
    assert cache.get("key1") == {"value": 42}


def test_cache_miss(tmp_path):
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=3600, cache_file=str(tmp_path / "cache.json"))
    assert cache.get("nonexistent") is None


def test_cache_expired(tmp_path):
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=0, cache_file=str(tmp_path / "cache.json"))
    cache.put("key", "value")
    assert cache.get("key") is None  # ttl=0 → immediately expired


def test_cache_persists_to_disk(tmp_path):
    from jade.data import DataCache

    cache_file = str(tmp_path / "persist.json")
    cache = DataCache(ttl_seconds=3600, cache_file=cache_file)
    cache.put("persistent", "data")

    # Create a new cache instance reading the same file
    cache2 = DataCache(ttl_seconds=3600, cache_file=cache_file)
    assert cache2.get("persistent") == "data"


def test_cache_overwrite(tmp_path):
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=3600, cache_file=str(tmp_path / "cache.json"))
    cache.put("key", "first")
    cache.put("key", "second")
    assert cache.get("key") == "second"


def test_cache_no_file_no_crash(tmp_path):
    """Cache without a file should work in-memory."""
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=3600)
    cache.put("key", "value")
    assert cache.get("key") == "value"


def test_cache_cleanup_expired_items(tmp_path):
    """Expired items should be removed from internal store."""
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=0, cache_file=str(tmp_path / "cache.json"))
    cache.put("will_expire", "gone")
    assert cache.get("will_expire") is None
    # Internal store should not have the key
    assert "will_expire" not in cache._store


def test_cache_with_different_types(tmp_path):
    """Cache should handle various data types."""
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=3600, cache_file=str(tmp_path / "cache.json"))
    cache.put("str", "hello")
    cache.put("int", 42)
    cache.put("float", 3.14)
    cache.put("list", [1, 2, 3])
    cache.put("dict", {"a": 1})
    assert cache.get("str") == "hello"
    assert cache.get("int") == 42
    assert cache.get("float") == 3.14
    assert cache.get("list") == [1, 2, 3]
    assert cache.get("dict") == {"a": 1}

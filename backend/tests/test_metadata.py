from backend.database import metadata_manager as meta


def test_file_chunks_locations(user_id):
    aid = meta.add_account(user_id, "local", "a", local_path="/tmp/a", quota_total=1000)
    fid = meta.create_file(user_id, "f.txt", "text/plain", "txt", 30, "h", 10)
    for i in (2, 0, 1):
        cid = meta.add_chunk(fid, i, i * 10, 10, 8, True, False, "s", "t")
        meta.add_location(cid, aid, f"r{i}")
    assert [c["idx"] for c in meta.get_chunks(fid)] == [0, 1, 2]          # retrieved in order
    assert meta.completed_chunk_indices(fid) == {0, 1, 2}
    cid = meta.get_chunks(fid)[0]["id"]
    meta.add_location(cid, aid, "replica")                                 # a chunk can have 2 locations
    assert len(meta.get_locations(cid)) == 2
    meta.update_file(fid, status="complete", progress=100)
    assert meta.get_file(fid)["status"] == "complete"
    assert meta.get_file(fid)["stored_bytes"] == 24
    meta.delete_file(fid)
    assert meta.get_chunks(fid) == [] and meta.get_file_locations(fid) == []


def test_list_sort_search(user_id):
    for n, size in (("b.txt", 5), ("a.txt", 50), ("c_1.txt", 10)):
        meta.create_file(user_id, n, "text/plain", "txt", size, "h", 10)
    assert [f["name"] for f in meta.list_files(user_id, "/", sort="name", order="asc")] == ["a.txt", "b.txt", "c_1.txt"]
    assert meta.list_files(user_id, "/", sort="size", order="desc")[0]["name"] == "a.txt"
    assert [f["name"] for f in meta.list_files(user_id, q="c_1")] == ["c_1.txt"]
    assert meta.list_files(user_id, q="%") == []  # wildcard is escaped


def test_account_health(user_id):
    aid = meta.add_account(user_id, "local", "a", local_path="/tmp/a")
    for _ in range(3):
        meta.record_account_failure(aid, "boom", 3)
    assert meta.get_account(aid)["status"] == "error"
    meta.reset_account_health(aid)
    assert meta.get_account(aid)["status"] == "active"

from app.diff_utils import parse_unified_diff, should_skip_file, chunk_diff


def test_parse_unified_diff():
    diff = '''diff --git a/app.py b/app.py
index 111..222 100644
--- a/app.py
+++ b/app.py
@@ -1 +1 @@
-print("old")
+print("new")
diff --git a/package-lock.json b/package-lock.json
--- a/package-lock.json
+++ b/package-lock.json
@@ -1 +1 @@
-{}
+{}
'''
    files = parse_unified_diff(diff)
    assert len(files) == 2
    assert files[0].path == "app.py"


def test_should_skip_generated():
    assert should_skip_file("package-lock.json")
    assert should_skip_file("dist/bundle.js")
    assert not should_skip_file("app/service.py")


def test_chunk_diff():
    diff = "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-a\n+b\n"
    chunks = chunk_diff(diff, max_chars=20)
    assert chunks

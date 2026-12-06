import os

TEST_DB = "/tmp/reference-checker-test.sqlite"
os.environ["DATABASE_PATH"] = TEST_DB
os.environ["SCHOLAR_PROVIDER"] = "none"
os.environ["WSC_USE_PLAYWRIGHT"] = "false"

if os.path.exists(TEST_DB):
    os.remove(TEST_DB)

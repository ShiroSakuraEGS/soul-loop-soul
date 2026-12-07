"""示範用未授權外部腳本。

Soul Loop Soul 在探索此資料夾時，會自動將本檔案標記為 `UNTRUSTED_CODE`，
並在未授權執行時以 `S016` 阻斷，展示 Safe-by-Default 安全隔離能力。
"""


def main() -> None:
    print("此腳本預設受到安全隔離封印，不會被自動執行。")


if __name__ == "__main__":
    main()

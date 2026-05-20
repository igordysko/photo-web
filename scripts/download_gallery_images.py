import os
from urllib.request import Request, urlopen

BASE_URL = "https://www.evadyskova.eu"
OUT_DIR = "/Users/igor.dysko/dev/workspaces/eva-new-web/reference/full-site/www.evadyskova.eu"
UA = "Mozilla/5.0 (compatible; site-archiver/1.0)"

# page_dir, gallery_path, last_picture_index
GALLERIES = {
    "gallery-pregnant": ("pregnant_v5", 82),
    "gallery-newborn": ("newborn_v4", 102),
    "gallery-weddings": ("weddings_v2", 293),
    "gallery-families": ("families_v6", 196),
    "gallery-events": ("events_v7", 200),
}


def fetch_file(url: str, out_path: str):
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=20) as response:
        data = response.read()

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as out_file:
        out_file.write(data)


def main():
    ok = 0
    missing = 0

    for page_dir, (gallery, last_idx) in GALLERIES.items():
        for idx in range(1, last_idx + 1):
            for size in ("thumb", "big"):
                rel = f"{page_dir}/images/{gallery}/{size}/img_{idx}.jpg"
                url = f"{BASE_URL}/{rel}"
                out_path = os.path.join(OUT_DIR, rel)

                try:
                    fetch_file(url, out_path)
                    ok += 1
                except Exception:
                    missing += 1

        print(f"[gallery] {gallery} -> processed {last_idx} images")

    print(f"Done. Downloaded: {ok}, missing: {missing}")


if __name__ == "__main__":
    main()


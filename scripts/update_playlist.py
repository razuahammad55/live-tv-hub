
import re
import unicodedata
import urllib.request
from pathlib import Path

# Playlist locations
MY_PLAYLIST = Path("tv.m3u")

FRIEND_PLAYLIST_URL = (
    "https://raw.githubusercontent.com/"
    "sm-monirulislam/AynaOTT_Auto_Update_Playlist/"
    "refs/heads/main/aynaott.m3u"
)


def normalize_name(name):
    """Normalize channel names for case-insensitive matching."""
    name = unicodedata.normalize("NFKC", name).casefold()
    return "".join(char for char in name if char.isalnum())


def get_channel_names(extinf):
    """Extract display name and tvg-name from an EXTINF line."""
    names = []

    display_name = extinf.split(",", 1)[-1].strip()
    if display_name:
        names.append(display_name)

    match = re.search(r'tvg-name="([^"]*)"', extinf, re.I)
    if match and match.group(1).strip():
        names.append(match.group(1).strip())

    return {normalize_name(name) for name in names if normalize_name(name)}


def parse_playlist(lines):
    """Find EXTINF entries and their corresponding stream URL lines."""
    records = []

    for i, line in enumerate(lines):
        if not line.lstrip().startswith("#EXTINF:"):
            continue

        url_index = None

        for j in range(i + 1, len(lines)):
            value = lines[j].strip()

            if not value:
                continue

            if value.startswith("#"):
                continue

            url_index = j
            break

        if url_index is not None:
            records.append({
                "extinf": line,
                "url_index": url_index,
                "names": get_channel_names(line),
                "url": lines[url_index].strip()
            })

    return records


def main():
    print("Downloading friend's playlist...")

    request = urllib.request.Request(
        FRIEND_PLAYLIST_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        friend_text = response.read().decode("utf-8-sig")

    friend_lines = friend_text.splitlines(keepends=True)

    if not friend_lines or not friend_lines[0].lstrip().startswith("#EXTM3U"):
        raise ValueError("Friend's playlist is invalid or empty.")

    my_text = MY_PLAYLIST.read_text(encoding="utf-8-sig")
    my_lines = my_text.splitlines(keepends=True)

    if not my_lines or not my_lines[0].lstrip().startswith("#EXTM3U"):
        raise ValueError("Your playlist is invalid or empty.")

    friend_records = parse_playlist(friend_lines)
    my_records = parse_playlist(my_lines)

    # Build a source index using normalized channel names.
    source_index = {}

    for record in friend_records:
        for name in record["names"]:
            source_index.setdefault(name, set()).add(record["url"])

    updated = 0
    unmatched = []
    ambiguous = []

    for record in my_records:
        matching_urls = set()

        for name in record["names"]:
            matching_urls.update(source_index.get(name, set()))

        if len(matching_urls) == 1:
            new_url = next(iter(matching_urls))
            old_url = record["url"]

            if old_url != new_url:
                my_lines[record["url_index"]] = (
                    new_url + (
                        "\n" if my_lines[record["url_index"]].endswith("\n")
                        else ""
                    )
                )
                updated += 1
                print(f"Updated: {record['extinf'].split(',', 1)[-1].strip()}")

        elif len(matching_urls) > 1:
            ambiguous.append(
                record["extinf"].split(",", 1)[-1].strip()
            )
        else:
            unmatched.append(
                record["extinf"].split(",", 1)[-1].strip()
            )

    # Only stream URL lines are modified.
    MY_PLAYLIST.write_text("".join(my_lines), encoding="utf-8")

    print("\n========== UPDATE REPORT ==========")
    print(f"Your channels: {len(my_records)}")
    print(f"Friend's channels: {len(friend_records)}")
    print(f"URLs updated: {updated}")
    print(f"Unmatched channels: {len(unmatched)}")
    print(f"Ambiguous matches: {len(ambiguous)}")

    if unmatched:
        print("\nUnmatched:")
        for name in unmatched:
            print(f" - {name}")

    if ambiguous:
        print("\nAmbiguous (left unchanged):")
        for name in ambiguous:
            print(f" - {name}")

    print("\nPlaylist processing completed.")


if __name__ == "__main__":
    main()

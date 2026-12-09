"""G03 step m: (re)insert the G03 section of data_ext/spotify/README.md from g03_m_readme_section.md (static text).
Replaces an existing G03 section, leaves the other sections untouched."""
import os, re
from g03_common import OUT, HERE

sec = open(os.path.join(HERE, "g03_m_readme_section.md"), encoding="utf-8").read()
fp = os.path.join(OUT, "README.md")
s = open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""
s = re.sub(r"\n## G03 \(\+ Spotify part of G13\).*?(?=\n## |\Z)", "", s, flags=re.S).rstrip("\n") + "\n"
open(fp, "w", encoding="utf-8").write(s + sec)
print("README sections:", re.findall(r"^## .*$", s + sec, flags=re.M))

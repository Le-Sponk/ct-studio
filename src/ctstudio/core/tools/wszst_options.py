"""The long options ``wszst create`` 2.42a accepts (its own and the global ones), by
whether they take a value: from Wiimm's option index (``wszst --help`` JSON, recorded in
``tests/fakes/recordings/wszst/2.42a/*-options.json``; ``test_wszst_extra`` checks they
match). Used to check ``[build] extra_wszst_args`` before the tool runs (P7-T06a)."""

from __future__ import annotations

NONE = """
    9laps all allow-all array auto-add bash breff breft brres bz bzip2 ct-code cybz cylz de
    encode-all encode-img extended-errors fast fast-mipmaps force help ignore ignore-setup
    in-order json le-04x le-menu lex-features lex-purge lex-rm-features lfl links logging
    lt-clear lz lzma makedoc minimap mipmaps next no-check no-colors no-compress no-echo
    no-encode no-mipmaps no-pager no-recurse no-wildcards null number overwrite pack parallel
    php preserve quiet remove-dest rm-aiparam sh strip szs test timing u8 update verbose
    version wbz wlz wu8 xhelp xyz yaz0 yaz1 ybz ylz zero
""".split()

REQUIRED = """
    DEST align align-breff align-breft align-brres align-lta align-pack align-u8 arenas arot
    ascale autoadd-path avar cache case chdir cmpr-default cname compatible compr config const
    cup-icons dest esc filter-bmg kcl kcl-flag kcl-script kmg-copy kmg-limit kmp ktpt2
    load-category load-kcl load-prefix log-cache lt-cond-bit lt-engine lt-game-mode
    lt-n-players lt-online lt-random macro-bmg max-file-size max-mipmaps max-width mdl
    mipmap-size n-mipmaps pat patch-bmg patch-files repair-xpflags rm-gobj rot scale shift
    slot speed-mod tform-kmp tform-script tiny title-screen tracks transform translate
    tri-area tri-height ui-source var warn width xrot xss ypos yrot yss zrot zss
""".split()

OPTIONAL = """
    battle colors export-flags le-code pt-dir repair-magics route-options wim0
""".split()

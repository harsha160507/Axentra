# Thin wrapper over tasks.py (on Windows: `mingw32-make <target>` or just `python tasks.py <target>`).
PY ?= python

.PHONY: check data data-small features rings join eval all api test gate status

check:      ; $(PY) tasks.py check
data:       ; $(PY) tasks.py data
data-small: ; $(PY) tasks.py data --small
features:   ; $(PY) tasks.py features
rings:      ; $(PY) tasks.py rings
join:       ; $(PY) tasks.py join
eval:       ; $(PY) tasks.py eval
all:        ; $(PY) tasks.py all
api:        ; $(PY) tasks.py api
test:       ; $(PY) -m pytest -q
gate:       ; $(PY) tasks.py gate $(P)
status:     ; $(PY) tasks.py status

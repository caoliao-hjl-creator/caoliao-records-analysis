#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if [ "$#" -lt 1 ]; then
  echo "Usage: run_python.sh <script> [args...]" >&2
  exit 2
fi

resolve_script() {
  input=$1

  case "$input" in
    /*)
      if [ -f "$input" ]; then
        printf '%s\n' "$input"
        return 0
      fi
      ;;
    *)
      if [ -f "$SCRIPT_DIR/$input" ]; then
        printf '%s\n' "$SCRIPT_DIR/$input"
        return 0
      fi
      if [ -f "$SCRIPT_DIR/$input.py" ]; then
        printf '%s\n' "$SCRIPT_DIR/$input.py"
        return 0
      fi
      ;;
  esac

  return 1
}

resolve_python() {
  for var_name in CAOLIAO_SKILLS_PYTHON CAOLIAO_RECORDS_PYTHON SKILL_PYTHON PYTHON PYTHON3; do
    eval "var_value=\${$var_name-}"
    if [ -n "${var_value}" ]; then
      if command -v "$var_value" >/dev/null 2>&1; then
        printf '%s\n' "$var_value"
        return 0
      fi
      if [ -x "$var_value" ]; then
        printf '%s\n' "$var_value"
        return 0
      fi
    fi
  done

  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done

  if command -v py >/dev/null 2>&1; then
    printf '%s\n' 'py:-3'
    return 0
  fi

  return 1
}

script_input=$1
shift

script_path=$(resolve_script "$script_input") || {
  echo "Python script not found: $script_input" >&2
  exit 1
}

python_spec=$(resolve_python) || {
  cat >&2 <<'EOF'
Python 3 runtime was not found.

Try one of these fixes:
- Set CAOLIAO_SKILLS_PYTHON to a Python executable visible to the current client
- Ensure the current shell can resolve python3, python, or py
- If the client gates external runtimes, request reusable approval for this wrapper instead of one-off py.exe commands
EOF
  exit 1
}

case "$python_spec" in
  py:-3)
    py -3 "$script_path" "$@"
    ;;
  *)
    "$python_spec" "$script_path" "$@"
    ;;
esac

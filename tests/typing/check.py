"""Run mypy, pyright and pyrefly over the files that must pass and the files that must fail.

A file is named ``*accepted.py`` or ``*rejected.py``. A line that must be rejected carries ``# pyrefly: ignore``:
pyrefly reports the comment as unused if it finds nothing to ignore, and the other checkers must report the line.
An error anywhere else is a failure.

Usage: ``python tests/typing/check.py [checker ...]``. All checkers run by default, and a missing one is an error.
"""

import json
import os
import shutil
import subprocess
import sys
import typing as t
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent.parent
EXPECTED_ERROR_MARK = '# pyrefly: ignore'

Location = t.Tuple[Path, int]
Errors = t.Dict[Location, str]


def _run(checker: str, *args: str, cwd: Path = ROOT) -> str:
    search_path = os.pathsep.join([str(Path(sys.executable).parent), os.environ.get('PATH', '')])
    executable = shutil.which(checker, path=search_path)
    if executable is None:
        sys.exit(f'{checker} is not installed')

    env = {**os.environ, 'MYPYPATH': os.pathsep.join([str(PROJECT_ROOT / 'packages'), str(PROJECT_ROOT)])}
    result = subprocess.run(  # noqa: S603
        [executable, *args], cwd=cwd, env=env, capture_output=True, text=True, check=False
    )
    # each checker exits with 1 when it finds errors, and with another code when it fails itself
    if result.returncode not in (0, 1):
        sys.exit(f'{checker} failed:\n{result.stdout}{result.stderr}')

    return result.stdout


def _run_mypy(files: t.List[str]) -> Errors:
    options = ['--strict', '--explicit-package-bases', '--follow-imports=silent', '--output=json']
    interpreter = f'--python-executable={sys.executable}'
    output = _run('mypy', *options, interpreter, *files, cwd=PROJECT_ROOT)
    problems = [json.loads(line) for line in output.splitlines()]
    return {
        (PROJECT_ROOT.joinpath(problem['file']).resolve(), problem['line']): problem['message']
        for problem in problems
        if problem['severity'] == 'error'
    }


def _run_pyright(files: t.List[str]) -> Errors:
    # files can not be combined with a project, whose settings are found in the working directory anyway
    output = _run('pyright', '--outputjson', f'--pythonpath={sys.executable}', *files)
    problems = json.loads(output)['generalDiagnostics']
    return {
        (Path(problem['file']).resolve(), problem['range']['start']['line'] + 1): problem['message']
        for problem in problems
        if problem['severity'] == 'error'
    }


def _run_pyrefly(files: t.List[str]) -> Errors:
    options = ['--output-format=json', f'--python-interpreter-path={sys.executable}']
    output = _run('pyrefly', 'check', *options, *files, cwd=PROJECT_ROOT)
    problems = json.loads(output)['errors']
    return {
        (PROJECT_ROOT.joinpath(problem['path']).resolve(), problem['line']): problem['description']
        for problem in problems
        if problem['severity'] == 'error'
    }


CHECKERS: t.Dict[str, t.Callable[[t.List[str]], Errors]] = {
    'mypy': _run_mypy,
    'pyright': _run_pyright,
    'pyrefly': _run_pyrefly,
}


def _get_expected_errors(files: t.Iterable[Path]) -> t.Set[Location]:
    return {
        (file, number)
        for file in files
        for number, line in enumerate(file.read_text(encoding='UTF-8').splitlines(), start=1)
        if EXPECTED_ERROR_MARK in line
    }


def _compare(errors: Errors, expected: t.Set[Location]) -> t.List[str]:
    missing = [f'{file}:{line}: accepted, but must be rejected' for file, line in sorted(expected - errors.keys())]
    unexpected = [
        f'{file}:{line}: {message.splitlines()[0]}'
        for (file, line), message in sorted(errors.items())
        if (file, line) not in expected
    ]
    return [*missing, *unexpected]


def main(names: t.Sequence[str]) -> int:
    accepted = sorted(ROOT.rglob('*accepted.py'))
    rejected = sorted(ROOT.rglob('*rejected.py'))
    expected = _get_expected_errors(rejected)
    files = [str(file) for file in [*accepted, *rejected]]

    report = []
    failed = False
    for name in names or CHECKERS:
        # an expected error does not show up in the output of pyrefly, because it is ignored
        problems = _compare(CHECKERS[name](files), set() if name == 'pyrefly' else expected)
        failed = failed or bool(problems)

        report.append(f'{name}: {len(files)} files, {len(expected)} expected errors, {len(problems)} problems')
        report.extend(f'  {problem}' for problem in problems)

    sys.stdout.write('\n'.join([*report, '']))
    return int(failed)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

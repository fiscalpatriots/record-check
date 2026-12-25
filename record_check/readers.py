"""Run the program under test on one document. The answer in the case file is never passed to it."""
import contextlib
import decimal
import importlib
import importlib.util
import inspect
import math
import multiprocessing
import numbers
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from .cases import RecordCheckError

CANNOT_READ = "cannot read"
MAX_QUOTE_WORDS = 12  # a saved run keeps only a short quote, because the documents belong to their publishers
TIME_LIMIT = 120  # seconds for each document


def _whole(text):
    """Text that can be saved. Half a character, left when a program cuts an emoji in two, becomes a question mark."""
    return str(text).encode("utf-8", "replace").decode("utf-8")


def tidy_answer(answer):
    """Turn what a reader returned into a number, a text, or None for "cannot read"."""
    if answer is None:
        return None
    if isinstance(answer, bool):
        return "yes" if answer else "no"
    if isinstance(answer, numbers.Integral):
        return int(answer)
    if isinstance(answer, (numbers.Real, decimal.Decimal)):
        if math.isinf(answer):
            raise RecordCheckError("a reader must return a number, text or None, not infinity")
        return None if math.isnan(answer) else float(answer)
    if isinstance(answer, str):
        answer = _whole(answer).strip()
        return None if answer.casefold().rstrip(".") in ("", CANNOT_READ) else answer
    raise RecordCheckError(f"a reader must return a number, text or None, not {type(answer).__name__}")


def _tidy(result):
    """A reader may return the answer alone, or (answer, reason, quoted words)."""
    answer, reason, words = (tuple(result) + (None, "", ""))[:3] if isinstance(result, tuple) else (result, "", "")
    quote = _whole(words or "").split()
    short = " ".join(quote[:MAX_QUOTE_WORDS]) + (" ..." if len(quote) > MAX_QUOTE_WORDS else "")
    return {"answer": tidy_answer(answer), "reason": _whole(reason or ""), "words": short}


def _what_stopped(error):
    """The error and its place in one line, such as "KeyError: 'a' (my_reader.py, line 12)"."""
    here = Path(__file__).parent
    steps = [s for s in traceback.extract_tb(error.__traceback__)
             if not s.filename.startswith("<") and Path(s.filename).parent != here]
    place = f" ({Path(steps[-1].filename).name}, line {steps[-1].lineno})" if steps else ""
    return f"{type(error).__name__}: {error}{place}"


def load_function(spec):
    """"path/to/file.py:function" or "module:function"."""
    where, _, name = spec.rpartition(":")
    if not where or not name.isidentifier():
        raise RecordCheckError(f'reader "{spec}" must look like path/to/file.py:function or module:function')
    try:
        if where.endswith(".py"):
            path = Path(where).resolve()
            sys.path.insert(0, str(path.parent))
            own_name = f"record_check_reader_{path.stem}"  # so a file called json.py cannot replace Python's own
            found = importlib.util.spec_from_file_location(own_name, path)
            module = importlib.util.module_from_spec(found)
            sys.modules[own_name] = module
            found.loader.exec_module(module)
        else:
            sys.path.insert(0, os.getcwd())
            module = importlib.import_module(where)
    except (Exception, SystemExit) as e:  # a file that calls sys.exit(0) must not end the check with "passed"
        raise RecordCheckError(f"cannot load {where}: {_what_stopped(e)}") from None
    if not callable(getattr(module, name, None)):
        raise RecordCheckError(f"{where} has no function called {name}")
    return getattr(module, name)


def show_every_character():
    """A Windows console may lack a character. Print "?" for it and go on."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace", line_buffering=True)


def _answer_documents(spec, pipe):
    """Runs in the reader's own process: load the function, then answer one document at a time.

    Sends back one result for each document, or a line of text that says what stopped it."""
    if hasattr(os, "setsid"):  # Mac and Linux: lead a group of its own, so that _stop reaches what it starts
        os.setsid()
    show_every_character()
    try:
        function = load_function(spec)
        try:
            wants_question = "question" in inspect.signature(function).parameters
        except (TypeError, ValueError):
            wants_question = False
        pipe.send({})  # the function is loaded
        while True:
            try:
                text, question = pipe.recv()
            except EOFError:  # the check has finished
                return
            pipe.send(_tidy(function(text, question=question) if wants_question else function(text)))
    except RecordCheckError as e:
        pipe.send(str(e))
    except (Exception, SystemExit) as e:
        pipe.send(_what_stopped(e))
    except KeyboardInterrupt:  # the check says so itself
        pass


@contextlib.contextmanager
def function_reader(spec, timeout=TIME_LIMIT):
    """A Python function, called in a process of its own, so that it cannot end the check by hanging or by leaving."""
    context = multiprocessing.get_context("spawn")  # the same way of starting on Windows, Mac and Linux
    ours, theirs = context.Pipe()
    process = context.Process(target=_answer_documents, args=(spec, theirs))
    process.start()
    theirs.close()  # so that the pipe breaks when the process ends

    def ask(too_late, *message):
        try:
            if message:
                ours.send(message)
            reply = ours.recv() if ours.poll(timeout) else None
        except (EOFError, OSError):
            process.join(5)
            raise RecordCheckError(f"{spec} ended its own process, with code {process.exitcode}") from None
        if reply is None:
            _stop(process)
            raise RecordCheckError(f"{too_late} in {timeout:g} seconds (--timeout changes the limit)")
        if isinstance(reply, str):
            raise RecordCheckError(reply)
        return reply

    try:
        ask(f"{spec} did not load")
        yield lambda text, question: ask("no answer", text, question)
    finally:
        ours.close()  # tells the process that the check has finished
        process.join(5)
        if process.is_alive():
            _stop(process)


def split_command(command, windows=os.name == "nt"):
    """The command in the form that starts it: one line on Windows, a list of words on Mac and Linux.

    On Windows the program is looked up as the terminal does it. Otherwise "python" would start the Python that runs
    this check, not the one of the active environment, and programs such as "npx" would not be found."""
    if windows:
        first = re.match(r'\s*(?:"([^"]+)"|([^\s"]+))(.*)', command, re.S)
        if first:
            program = first.group(1) or first.group(2)
            return f'"{shutil.which(program) or program}"{first.group(3)}'
    else:
        try:
            words = shlex.split(command)
        except ValueError as e:
            raise RecordCheckError(f"cannot read the command: {e}") from None
        if words:
            return words
    raise RecordCheckError("the command is empty")


def _stop(process):
    """Stop a process and all it started. Otherwise a program that hangs behind "cmd /c" or "sh -c" would run on."""
    with contextlib.suppress(OSError):  # it may have ended already
        if os.name == "nt":
            tool = Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
            subprocess.run([str(tool), "/T", "/F", "/PID", str(process.pid)], capture_output=True)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(OSError):
        process.kill()


def command_reader(command, timeout=TIME_LIMIT):
    """Run any command. The document arrives on standard input; the command prints the answer and nothing else."""
    words = split_command(command)

    def run(document, env):
        try:
            process = subprocess.Popen(words, stdin=document, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                                       start_new_session=True)  # has no effect on Windows
        except OSError as e:
            raise RecordCheckError(f"cannot start the command: {e}") from None
        try:
            return process.communicate(timeout=timeout) + (process.returncode,)
        except BaseException as e:  # too slow, or somebody pressed Ctrl+C
            _stop(process)
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                process.communicate(timeout=5)
            if isinstance(e, subprocess.TimeoutExpired):
                raise RecordCheckError(f"no answer in {timeout:g} seconds (--timeout changes the limit)") from None
            raise

    def read(text, question):
        env = dict(os.environ, RECORD_CHECK_QUESTION=question)
        env.setdefault("PYTHONIOENCODING", "utf-8")  # so a Python command reads the document correctly on Windows
        with tempfile.TemporaryFile() as document:  # a pipe could block when a command does not read a long document
            document.write(text.encode("utf-8"))
            document.seek(0)
            out, err, code = run(document, env)
        if code:
            tail = err.decode("utf-8", "replace").strip()[-500:]
            raise RecordCheckError(f"the command ended with code {code}: {tail}")
        try:
            lines = out.decode("utf-8-sig").strip().splitlines()
        except UnicodeDecodeError:
            lines = ["\0"]
        if any("\0" in line for line in lines):  # "caf?" would be marked wrong, and nobody would know why
            raise RecordCheckError("the command did not print plain UTF-8 text")
        if not lines:  # a broken chain of commands often prints nothing and still ends with code 0
            raise RecordCheckError(f'the command printed nothing; it must print the answer, or "{CANNOT_READ}"')
        if len(lines) > 1:
            raise RecordCheckError(f"the command printed {len(lines)} lines; it must print only the answer")
        return _tidy(lines[0])

    return read


def run_reader(read, data, texts):
    """One result per case. A crash stops the run: it is never counted as "cannot read"."""
    results = []
    for case in data["cases"]:
        try:
            result = read(texts[case["id"]], case["question"])
        except RecordCheckError as e:
            raise RecordCheckError(f"the reader stopped on {case['id']}: {e}") from None
        except (Exception, SystemExit) as e:
            raise RecordCheckError(f"the reader stopped on {case['id']}: {_what_stopped(e)}") from None
        results.append({"id": case["id"], **result})
    return results

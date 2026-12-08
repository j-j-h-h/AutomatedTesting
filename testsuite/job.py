from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(runtime):
    runtime.tasks.run(str(HERE / 'testscript.py'))

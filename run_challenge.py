"""One-command offline evaluation; failures propagate to the caller."""
import subprocess
import sys
from time import perf_counter


def main():
    start = perf_counter()
    for args in (
        ['-m', 'unittest', 'discover', '-s', 'tests/challenge', '-v'],
        ['-m', 'src.challenge.main', *sys.argv[1:]],
        ['-m', 'src.challenge.benchmark'],
    ):
        subprocess.run([sys.executable, *args], check=True)
    print(f'Offline evaluation completed in {perf_counter()-start:.3f}s', flush=True)


if __name__ == '__main__':
    main()

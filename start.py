import runpy
import sys

# Pass the arguments just like the terminal command
sys.argv = ["web", "--cache", ".runelite-offline/cache"]

# Run the 'web' module as __main__
runpy.run_module("web", run_name="__main__", alter_sys=True)
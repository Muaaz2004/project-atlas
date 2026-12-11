# Level 3: prompt-driven segmentation ("slow brain, fast eyes")

## Setup (under 2 minutes)
```
cd candidate/vision
pip install -r requirements.txt
cp .env.example .env      # Windows: copy .env.example .env
```
Fill in `.env` (OpenAI-compatible endpoint, or a Gemini `.../v1beta` URL). `.env` is git-ignored.

## Run
```
python runner.py --prompt "the red mug" --video clip.mp4 --show
python runner.py --prompt "the red mug" --live 0 --show          # webcam
python runner.py --prompt "the red mug" --live frames_folder/
python test_and_benchmark.py                                     # offline tests, no key
```
Offline without a key: add `--mock-box x,y,w,h` (box in the 640-wide working frame).

## Files
`grounder.py` (async model adapter), `segmenter_tracker.py` (mask and geometry), `pipeline.py` (`process_frame`), `runner.py` (CLI), `out/` (sample results).

## Known limits
Tracking uses colour, so it struggles with camouflaged objects, big lighting changes and identical look-alikes. The live API path has been written to the OpenAI and Gemini formats but not yet run against a real key.

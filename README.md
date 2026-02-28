# Flashcard App

A modern desktop flashcard app built with Python + Tkinter for Lithuanian to English learning.

## Release
- Current release: `v1.0.1`
- Download source from the GitHub Releases page:
  `https://github.com/JoshuaDeGreat/Flashcard-app/releases`

## Features
- Clean, modern UI with keyboard shortcuts
- Random flashcard practice with reveal/hide answers
- Mark/unmark difficult cards
- Marked cards persist across sessions
- Import flashcards from a single `.txt` file using explicit pairs
- Add new cards directly in the app
- Appearance settings with saved theme/background color

## Flashcard File Format
Use this exact layout:

```txt
Lithuanian: "Labas"
English: "Hello"
Lithuanian: "Ačiū"
English: "Thank you"
```

## Run Locally
1. Install Python 3.11+ (or compatible).
2. From the project folder, run:

```bash
python main.py
```

## Data Files
- `data/flashcards.txt` - main deck
- `data/marked_flashcards.txt` - persisted marked cards
- `data/settings.txt` - available background options
- `data/saved_setting.txt` - last selected background color

## License
MIT (see `LICENSE`)

## Shortcuts
- `Space` - new card
- `Enter` - reveal/hide answer
- `M` - mark/unmark current card
- `Ctrl+L` - open marked cards
- `Ctrl+I` - import flashcards file
- `F1` - import help

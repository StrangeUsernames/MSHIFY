# MSHIFY

Convert levels, props, and characters from Star Wars games and common 3D formats into assets for **Star Wars Battlefront II (2005)**. MSHIFY can produce `.msh` models and textures, prop `.odf` files, and `.wld` worlds for WorldEdit or ZeroEditor. It also includes tools to inspect and beautify existing `.msh` files.

MSHIFY runs from `MSHIFY.bat`, a Windows .bat file that opens a text menu. Double-click it to start. A browser-based model viewer/editor is also included.

## Getting started

1. On this repository's GitHub page, select **Code → Download ZIP**. Extract the ZIP and open the folder containing `MSHIFY.bat`.
2. Install Python 3.8 or newer and enable **Add python.exe to PATH** during setup.
3. Run `MSHIFY.bat` and choose an operation from the menu.
4. For detailed setup, options, and troubleshooting, read the [first-time user guide](docs/MSHIFY_README_First_Time.txt).

Some operations install Pillow or NumPy; others expect them to be available. For a first conversion, install both with `python -m pip install Pillow numpy` using the Python installation you intend to run. Blender, Frosty Editor and game-specific exporters are needed only for particular inputs; see the guide for details. No game files are included.

## Repository layout

`MSHIFY.bat` and the Python files are kept together in the repository root because the .bat file expects that layout. The `docs/` directory contains the user guide. Runtime settings, logs, and generated backups are not tracked.

## License

MIT. See [LICENSE](LICENSE).

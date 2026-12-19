#!/bin/bash
# Installer of the ecoser app for macOS and Linux, as those of borreguil-detector and MonitorEO. Paste in a terminal:
#
#   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/unix/install.sh)"
#
# It installs in ~/ecoser (the folder of the data of the app), without administrator rights:
#   - micromamba (the package installer of conda-forge), in ~/ecoser/micromamba;
#   - the Python environment of ecoser (natcap.invest, GDAL, Streamlit... of environment.yml), in ~/ecoser/env;
#   - ecoser itself, from its latest release (or ECOSER_REF: a tag, branch or commit; main if there is no release yet).
# Then it puts the app "ecoser" on the Desktop (macOS: an .app that writes its messages to ~/ecoser/output.log; Linux:
# a .desktop entry in the menu of applications) and opens it. At every start the app looks for a newer release.
# If the environment exists, was made with the same environment.yml and passes the self-test, it is kept and only
# ecoser is updated. ECOSER_REINSTALL=1 makes it again. Other variables: ECOSER_HOME (the folder), ECOSER_DESKTOP,
# ECOSER_NO_OPEN=1 (do not open the app at the end), ECOSER_OLD_SAFARI=1 (install even with Safari < 16.4, to use the
# app in Chrome or Firefox).
# Everything is inside main, called at the end: a download cut halfway runs nothing.

main() {
	set -Eeuo pipefail
	unset PYTHONPATH PYTHONHOME CONDA_SUBDIR PIP_USER PIP_TARGET PIP_PREFIX PIP_REQUIRE_VIRTUALENV
	REPO=monitoreo-obsnev/ecoser
	DIR="${ECOSER_HOME:-$HOME/ecoser}"
	ENV="$DIR/env"
	ENV_COPY="$ENV/.ecoser-environment.yml"
	MAMBA_DIR="$DIR/micromamba"
	MAMBA="$MAMBA_DIR/micromamba"
	DESKTOP="${ECOSER_DESKTOP:-$HOME/Desktop}"

	fail() {
		echo
		echo "ERROR: $1"
		if [ $# -gt 1 ]; then printf '%s\n' "${@:2}"; else
			echo "Check the connection to the internet and run the installer again. The lines above say what failed."
			echo "If it keeps failing, report it at https://github.com/$REPO/issues"
		fi
		read -r -p "Press Enter to close. " _ < /dev/tty || true
		exit 1
	}
	trap 'fail "the installation stopped (the lines above say where)."' ERR

	echo "Installer of ecoser"
	echo "==================="
	echo "It installs in $DIR, without administrator rights, Python and the libraries of ecoser (about 0.5 GB to"
	echo "download and 2 GB on disk, only the first time)."
	echo

	OS="$(uname -s)"
	case "$OS-$(uname -m)" in
		Darwin-arm64) PLATFORM=osx-arm64 ;;
		Darwin-x86_64) PLATFORM=osx-64 ;;
		Linux-x86_64) PLATFORM=linux-64 ;;
		Linux-aarch64) PLATFORM=linux-aarch64 ;;
		*) fail "this computer is not supported ($OS $(uname -m))." ;;
	esac
	if [ "$OS" = Darwin ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
		PLATFORM=osx-arm64  # a Terminal under Rosetta says x86_64 on Apple Silicon
	fi

	# The window of the app uses the web engine of Safari, and Streamlit needs that of Safari 16.4 or later
	if [ "$OS" = Darwin ]; then
		SAFARI="$(defaults read /Applications/Safari.app/Contents/Info.plist CFBundleShortVersionString 2>/dev/null || true)"
		if [ -n "$SAFARI" ] && [ "${ECOSER_OLD_SAFARI:-0}" != 1 ] \
			&& ! printf '%s\n' "$SAFARI" | awk -F. '{ exit !($1 > 16 || ($1 == 16 && $2 >= 4)) }'; then
			fail "this Mac has Safari $SAFARI, and the window of the app needs the web engine of Safari 16.4 or later." \
				"Update macOS in System Settings, General, Software Update, and run the installer again. To use the app" \
				"in Chrome or Firefox instead, run the installer with ECOSER_OLD_SAFARI=1 and a space before it."
		fi
	fi

	# a Python running the app (not this installer, whose own text names the launcher)
	for PID in $(pgrep -f "ecoser[.]app[.]launcher" 2>/dev/null || true); do
		if ps -o comm= -p "$PID" 2>/dev/null | grep -qi python; then
			fail "ecoser is open." "Close the window of the app and run the installer again."
		fi
	done
	mkdir -p "$DIR"

	# The version of ecoser: ECOSER_REF, or its latest release, or main
	REF="${ECOSER_REF:-}"
	if [ -z "$REF" ]; then
		# the address that releases/latest redirects to (.../releases/tag/v0.1.0): no limit of the API of GitHub
		LATEST=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest" 2>/dev/null || true)
		case "$LATEST" in
			*/releases/tag/*) REF="${LATEST##*/}" ;;
			*) echo "ecoser has no release yet, or GitHub could not be reached: installing its branch main."
			   REF=main ;;
		esac
	fi
	echo "ecoser: $REF"
	TMP="$DIR/download"
	rm -rf "$TMP" && mkdir -p "$TMP"
	curl -fsSL -o "$TMP/environment.yml" "https://raw.githubusercontent.com/$REPO/$REF/environment.yml" \
		|| fail "could not download the list of libraries (environment.yml) of ecoser $REF."

	# the lines that matter (the pin of monitoreo does not: ecoser installs its latest release before downloading)
	lines() { sed -e 's/[[:space:]]*#.*$//' -e '/^[[:space:]]*$/d' -e '/monitoreo @/d' "$1"; }
	selftest() { PYTHONNOUSERSITE=1 "$ENV/bin/python" -s -m ecoser.app.launcher --selftest; }
	install_ecoser() {
		PYTHONNOUSERSITE=1 "$ENV/bin/python" -s -m pip install --quiet --no-deps --force-reinstall \
			"ecoser @ https://github.com/$REPO/archive/$REF.zip" || fail "could not install ecoser $REF."
		printf '%s' "$REF" > "$ENV/.ecoser-ref"
	}

	if [ "${ECOSER_REINSTALL:-0}" != 1 ] && [ -x "$ENV/bin/python" ] && [ -f "$ENV_COPY" ] \
		&& [ "$(lines "$ENV_COPY")" = "$(lines "$TMP/environment.yml")" ]; then
		echo "The Python environment is already in $ENV: updating ecoser only."
		install_ecoser
		selftest || fail "ecoser $REF does not pass its self-test (the lines above say why)." \
			"Run the installer again with ECOSER_REINSTALL=1 and a space before it."
	else
		mkdir -p "$MAMBA_DIR"
		if [ -x "$MAMBA" ] && ! "$MAMBA" --version >/dev/null 2>&1; then rm -f "$MAMBA"; fi
		if [ ! -x "$MAMBA" ]; then
			echo "1/3 Downloading micromamba..."
			URL="https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-$PLATFORM"
			curl -fL --progress-bar -o "$MAMBA.part" "$URL" || fail "could not download micromamba."
			SHA=$(curl -fsL "$URL.sha256") || fail "could not download the checksum of micromamba."
			if command -v shasum >/dev/null 2>&1; then GOT=$(shasum -a 256 "$MAMBA.part" | cut -d' ' -f1)
			else GOT=$(sha256sum "$MAMBA.part" | cut -d' ' -f1); fi
			[ "$GOT" = "$SHA" ] || fail "the download of micromamba is damaged."
			chmod +x "$MAMBA.part" && mv "$MAMBA.part" "$MAMBA"
		fi
		echo "2/3 Installing Python and the libraries of ecoser (several minutes)..."
		rm -rf "$ENV"
		export MAMBA_ROOT_PREFIX="$MAMBA_DIR" PYTHONNOUSERSITE=1
		"$MAMBA" create -y -p "$ENV" -f "$TMP/environment.yml" || fail "could not install the Python environment."
		"$MAMBA" clean -y --all >/dev/null 2>&1 || true
		echo "3/3 Installing ecoser and checking it..."
		install_ecoser
		selftest || fail "the environment is installed, but the self-test of ecoser fails (the lines above say why)."
		cp "$TMP/environment.yml" "$ENV_COPY"  # only once the environment works
	fi
	rm -rf "$TMP"

	ICON="$("$ENV/bin/python" -s -c 'import ecoser.app, os; print(os.path.join(os.path.dirname(ecoser.app.__file__), "assets", "icon.png"))')"
	if [ "$OS" = Darwin ]; then
		APP="$DESKTOP/ecoser.app"
		echo "Creating the app ecoser in $DESKTOP..."
		mkdir -p "$DESKTOP"
		rm -rf "$APP"
		mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
		SET="$DIR/icon.iconset"
		rm -rf "$SET" && mkdir -p "$SET"
		for s in 16 32 128 256; do
			sips -z $s $s "$ICON" --out "$SET/icon_${s}x${s}.png" >/dev/null 2>&1 || true
			sips -z $((s * 2)) $((s * 2)) "$ICON" --out "$SET/icon_${s}x${s}@2x.png" >/dev/null 2>&1 || true
		done
		iconutil -c icns "$SET" -o "$APP/Contents/Resources/ecoser.icns" >/dev/null 2>&1 || true
		rm -rf "$SET"
		cat > "$APP/Contents/Info.plist" <<-PLIST
		<?xml version="1.0" encoding="UTF-8"?>
		<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
		<plist version="1.0"><dict>
			<key>CFBundleName</key><string>ecoser</string>
			<key>CFBundleIdentifier</key><string>es.ugr.obsnev.ecoser</string>
			<key>CFBundleExecutable</key><string>ecoser</string>
			<key>CFBundleIconFile</key><string>ecoser</string>
			<key>CFBundlePackageType</key><string>APPL</string>
			<key>CFBundleVersion</key><string>1</string>
			<key>NSHighResolutionCapable</key><true/>
		</dict></plist>
		PLIST
		{
			echo '#!/bin/bash'
			echo '# Opens ecoser in its window (made by its installer). Its messages go to output.log, in the folder ecoser.'
			printf 'DIR=%q\nENV=%q\n' "$DIR" "$ENV"
			cat <<-'RUN'
			OUT="$DIR/output.log"
			if [ -f "$OUT" ] && [ "$(stat -f %z "$OUT")" -gt 5000000 ]; then mv -f "$OUT" "$OUT.old"; fi
			unset PYTHONPATH PYTHONHOME
			export PYTHONNOUSERSITE=1 ECOSER_DATA_DIR="$DIR" ECOSER_OUTPUT="$OUT"
			exec "$ENV/bin/python" -s -m ecoser.app.launcher "$@" >> "$OUT" 2>&1
			RUN
		} > "$APP/Contents/MacOS/ecoser"
		chmod +x "$APP/Contents/MacOS/ecoser"
		echo
		echo "Done. To open ecoser again: double click on ecoser, on the Desktop. You can close the Terminal."
		[ "${ECOSER_NO_OPEN:-0}" = 1 ] || open "$APP"
	else
		RUNNER="$DIR/ecoser"
		{
			echo '#!/bin/bash'
			printf 'DIR=%q\nENV=%q\n' "$DIR" "$ENV"
			cat <<-'RUN'
			OUT="$DIR/output.log"
			if [ -f "$OUT" ] && [ "$(stat -c %s "$OUT")" -gt 5000000 ]; then mv -f "$OUT" "$OUT.old"; fi
			unset PYTHONPATH PYTHONHOME
			export PYTHONNOUSERSITE=1 ECOSER_DATA_DIR="$DIR" ECOSER_OUTPUT="$OUT"
			exec "$ENV/bin/python" -s -m ecoser.app.launcher "$@" >> "$OUT" 2>&1
			RUN
		} > "$RUNNER"
		chmod +x "$RUNNER"
		ENTRY="[Desktop Entry]
Type=Application
Name=ecoser
Comment=Ecosystem services fed by MonitorEO
Exec="$RUNNER"
Icon=$ICON
Terminal=false
Categories=Science;Education;"
		mkdir -p "$HOME/.local/share/applications"
		printf '%s\n' "$ENTRY" > "$HOME/.local/share/applications/ecoser.desktop"
		if [ -d "$DESKTOP" ]; then
			printf '%s\n' "$ENTRY" > "$DESKTOP/ecoser.desktop" && chmod +x "$DESKTOP/ecoser.desktop"
		fi
		echo
		echo "Done. ecoser is in the menu of applications (and on the Desktop), or run $RUNNER."
		echo "Without GTK or Qt for its window, the app opens in the browser."
		[ "${ECOSER_NO_OPEN:-0}" = 1 ] || (nohup "$RUNNER" >/dev/null 2>&1 &)
	fi
}

main "$@"

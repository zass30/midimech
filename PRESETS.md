# Song presets

Use the full window (lite=false). Startup uses C major and octave -1. To return
to the previous octave, set `startup_octave=0` under `[general]` in settings.ini.
Split starts off unless you explicitly set `split=true`.

1. Set the board up as you normally would. For F minor from startup, press
   TR> five times, then <MOD twice. Check for F Minor and Octave -1.
2. Click **PRESETS** then **SAVE AS**, type a song name and press Enter.
   The window title shows the current song, key and octave. An asterisk marks unsaved edits.
3. Click a song to recall it. Scroll the five-row list with the wheel or use
   the arrows. Hover over a shortened name to read it in full.
4. **MANAGE** opens the current song. Right-click a different song or use the
   arrows in Manage to edit it without loading it. **SAVE** writes the current
   board to the playing song only. **RENAME**, **MOVE UP**, **MOVE DOWN** and
   **DELETE** act on the song shown in Manage. Deletion requires confirmation.
5. With the window focused, **Ctrl+1** through **Ctrl+9** recall the first
   nine songs in list order. **Ctrl+0** recalls startup. Esc or a click outside
   closes the overlay.

Change songs between phrases. Recall stops sounding notes and clears sustain.
Release the pads and pedals before switching. A split song requires the split
MIDI port. Each song stores octave, tonic, scale, mode, split, right octave offset,
note spelling and board position, rotation and flip. MIDI devices, MPE, pedal
settings and synth patches remain separate.

Keep `presets.json` with `settings.ini` in the writable folder where you run
Midimech. Copy both files when upgrading. Open **MANAGE** and choose
**SET AS STARTUP** to mark a saved song with a gold star. Save edits first.
The star follows the song when reordered. **CLEAR STARTUP** restores the normal
settings.ini startup on the next launch and leaves the current board alone.
Deleting the startup song also clears the choice. If a required split port is
unavailable at launch, Midimech keeps your choice and uses the normal settings.

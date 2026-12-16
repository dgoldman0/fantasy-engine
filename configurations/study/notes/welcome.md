# Study: Astronomy and the Solar System

This Practice brings together a freely licensed astronomy reference corpus,
working notes, public space-science feeds, and an Agent that summarizes
sources with exact citations.

## What this Practice binds

- **Sources** (`/study/sources`): 21 U.S. Government public-domain NASA
  planetary fact sheets, comparative metric CSV table, Goddard astrophysics
  primers, and NASA planetary science PDFs, plus `LICENSES.md` documenting
  every source URL and verified public-domain determination.
- **The solar system** (`corpus` in Library): every document in Sources
  imported as a sealed capture, with each PDF extracted into page-labelled
  text (`[page 1]`, `[page 2]`, ...) linked back to the original PDF file.
- **Summaries** (`summaries` in Library): where the Agent writes reviewed
  summaries with exact-revision lineage pointing to the captures it read.
- **Notes** (`/study/notes`): your own Markdown working notes (this folder).
- **Astronomy news** (`news`) and **NASA missions** (`missions`): public
  NASA RSS feeds in Streams, fetched only when you choose to refresh them.

## Trying it out

1. Browse **The solar system** in Library, or open **File Explorer** from the
   launcher (`Alt+L`) to preview one of the NASA PDFs such as
   `early-mars-climate.pdf` or `pluto-charon-colors.pdf`.
2. Switch the Agent to **Practice read only** or **Practice assist** and ask
   it to compare two corpus documents or summarize a PDF; its answers cite
   each exact capture revision and page label (`[1, p. 2]`).
3. Ask the Agent in **Practice assist** to save a summary into **Summaries**,
   review the proposed document and its lineage, and approve it to commit.
4. Open **Streams** from the launcher to refresh the astronomy feeds, or open
   `planetary-metrics.csv` in **Grid** to inspect planetary parameters side
   by side.

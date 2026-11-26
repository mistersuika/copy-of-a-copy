# Copy of a Copy

A generative work about learning from one's own output. A very small machine looks at an abstract painting, remembers what it can, and redraws it from memory. Then it forgets the painting and learns again, this time only from its own copy. After a hundred generations, the work has dissolved into a soft, greyish surface in which the ghost of the original composition can still be guessed.

![The original and the hundredth copy](docs/comparison.png)

## The idea

Machine learning models are increasingly trained on data that earlier models produced. Research on this loop, often called model collapse, shows a consistent pattern: what is rare in the data is the first to go, the variety of what the model can produce narrows, and its output drifts toward a bland average.

This piece makes that loop visible with an image. Nothing about it is simulated afterwards: each copy is the honest output of a model that was trained on the copy before it, and the losses are measured rather than drawn.

## How the copyist works

The copyist is deliberately simple, so that every loss can be explained.

- **Learning.** It takes 2,000 glances at the current image: 8 by 8 pixel patches at random places. It summarises them with k-means: the patches are grouped into at most 64 groups, and each group is remembered only as its average patch, together with how many glances fell into it. A group that no glance resembles is forgotten.
- **Recalling.** To redraw the image, it walks over it on a grid of patches that overlap by half. At each place it compares the coarse layout of the patch, the average colour of its four quarters, with the layout of every remembered prototype, and picks one at random: a closer prototype is much more likely, and a prototype it saw more often is somewhat more likely. The chosen average patches are laid down with a soft triangular window, so that overlapping neighbours blend into one surface.
- **Starting again.** The copy is saved as an ordinary 8-bit image. The next generation learns from that image alone and redraws it. Each generation uses its own random source derived from the seed, so the whole run is reproducible.

There is no blur, no fading and no colour shift applied on purpose. Every loss comes from one of four places:

1. **What it never glanced at.** A small dot or a thin line covers so few pixels that it is rarely seen, and a detail that is not seen often enough does not get a prototype of its own.
2. **Averages instead of examples.** A prototype is the mean of everything that resembled it. Two slightly different blues become one blue; a sharp edge seen at slightly different positions becomes a soft one.
3. **A preference for the familiar.** When two prototypes fit, the more common one tends to win, so common colours spread at the expense of rare ones.
4. **Blending.** Where two recalled patches overlap, they are mixed. This is how the copyist draws, not an extra step, but it is one of the reasons edges soften.

A single copy keeps the composition almost intact. It is the repetition, learning from what was learned, that carries the work away.

## The original

Generation zero is a seeded composition in the spirit of early modernist colour studies: a loose grid of colour fields separated by fine paper gaps, large discs and a ring laid over it as glazes, a few drawn lines, a faint paper grain, and a handful of small dots in colours that appear nowhere else. The dots, lines and grain are the rare details; the fields are the common ones.

## The generations

![Generations 0, 1, 2, 5, 10, 20, 50 and 100](docs/generations.png)

In the first copy the composition is still whole, but the paper grain is gone, the drawn lines have broken into faint dashes, and the accent dots have turned into small, blurred and partly miscoloured marks. Over the next ten generations the gaps between fields close, the ring breaks up and the warmest colours fade. By generation fifty only a few large shapes remain, and they keep merging into one another.

## What is measured

Every generation is measured on the 8-bit image exactly as it is saved.

- **Original colours left:** how many colours of the original are still present. A colour counts as present when at least 0.05 % of the pixels lie within a distance of 24 of it in RGB (on the 0 to 255 scale).
- **Colourfulness:** the colourfulness measure of Hasler and Suesstrunk (2003), based on the red-green and yellow-blue opponent channels. Grey images score close to zero.
- **Contrast:** the standard deviation of lightness.
- **Edges:** the average difference in lightness between neighbouring pixels.
- **Entropy:** the entropy of the colour histogram, in bits, after rounding each channel to 16 levels. It is written to the CSV file but not drawn.

![The colours of the original followed through every generation, and the measured losses](docs/measures.png)

The upper part follows each colour of the original through the generations. Every pixel of a copy is assigned to the nearest colour of the original; a band's height is the share of pixels assigned to it, and the band is painted with the average of those pixels. Warm colours narrow and disappear first, and the remaining bands drift toward grey.

For the default seed, 4, the run gives:

| Generation | Original colours left | Colourfulness | Contrast | Edges |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 15 | 66.9 | 61.5 | 4.51 |
| 1 | 11 | 63.0 | 58.8 | 2.71 |
| 10 | 9 | 49.7 | 53.9 | 1.46 |
| 20 | 6 | 41.1 | 52.2 | 1.27 |
| 50 | 4 | 26.7 | 48.5 | 1.08 |
| 100 | 4 | 19.0 | 44.8 | 0.88 |

Most of the drop in edges at the first copy is the paper grain, which no prototype keeps.

## Running it

Requires Python 3.10 or newer. There are no dependencies to install.

Render a lineage of one hundred copies:

```sh
PYTHONPATH=src python3 -m copy_of_a_copy render --seed 4 --generations 100 -o out
```

This writes `original.png`, `copy-100.png`, `comparison.png`, `generations.png`, `measures.png` and `measures.csv` to `out/`. Add `--all` to also write every generation to `out/generations/`. A run of one hundred generations takes about two and a half minutes.

Open the local viewer, which draws the copies in the background and lets you step through them:

```sh
PYTHONPATH=src python3 -m copy_of_a_copy serve
```

Then open http://127.0.0.1:8772/ in a browser. Pages that are not ready yet reload themselves until the copyist reaches them.

Regenerate the images in `docs/`:

```sh
PYTHONPATH=src python3 -m copy_of_a_copy docs
```

The project can also be installed with `pip install .`, which provides the `copy-of-a-copy` command.

## Tests

```sh
PYTHONPATH=src:tests python3 -m unittest discover -s tests
```

## Limits

- The copyist is a toy: k-means over image patches, not a neural network. It shows the mechanism of a model trained on its own output, not the behaviour of any particular system.
- Part of the softening comes from the way this copyist draws, by blending averaged patches. A copyist with a sharper way of drawing would lose detail more slowly, though it would still lose what it rarely sees.
- The decline slows down as the image becomes simpler, because a simple image is easy to remember. After a hundred generations the surface is muted and soft but not perfectly uniform.
- The measures are deliberately plain. "Original colours left" depends on a fixed tolerance, and a blend can occasionally land close to a colour that has otherwise disappeared.

## Privacy and security

Rendering reads no input other than the seed and the number of generations, and writes only the requested PNG files, which contain image data and no metadata, and a CSV file of measures. The viewer listens on `127.0.0.1` only, is read-only, uses no JavaScript and no cookies, keeps no logs and holds its single lineage in memory. See [SECURITY.md](SECURITY.md) for details.

## Project layout

```
src/copy_of_a_copy/
  artwork.py     the original composition
  copyist.py     learning and recalling: the model itself
  lineage.py     the chain of generations
  measures.py    what is measured on every copy
  sheets.py      the comparison, the generations and the measures sheets
  render.py      rendering to files
  raster.py      image helpers
  font.py        small pixel font for labels
  pngutil.py     minimal PNG encoder
  pages.py       HTML pages for the viewer
  server.py      local read-only HTTP viewer
  cli.py         command line
tests/           unit tests
docs/            images used in this README
```

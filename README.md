# SurfacePack

An experimental lossless archive format for the sparse surface labels used to train papyrus segmentation models. Each block decodes independently. A contributor can cache or transfer selected annotation blocks and restore a working copy with the same label values, including the difference between background and an unlabelled region.

**40 of 40 blocks restored exactly.** In this sample, the archive occupies 83,854 bytes, down from 549,520 bytes in the published Blosc files. The reduction is 84.74% by total bytes. This measures storage of surface annotations only. It says nothing about compression of raw CT, ink detection accuracy or the entire corpus.

## Reproduce

On Linux, use Python 3.10 or later, g++ with C++17, the zlib development headers, libblosc 1.21.5 with Zstd, libzstd and curl. No Python packages or GPU are needed.

```sh
g++ -std=c++17 -O3 -Wall -Wextra surfacepack.cpp -lz -o surfacepack
python3 test.py
# After reviewing the data terms below, download only the 40 listed blocks.
mkdir -p run
cd run
python3 ../benchmark.py --fetch
```

Run from a fresh directory. The benchmark reads trusted public Blosc chunks, checks header sizes, encodes and decodes each cube, and compares all 2,097,152 bytes per cube. It also restores a compatible Blosc block and verifies the decompressed bytes again. A failed check stops the run. Compare the new results.csv against the [reference measurements](results.csv). Exact times and Zstd sizes can vary by machine and library version.

## Sample and results

All three arrays are level 0 under [surfaces/2um_032726](https://huggingface.co/buckets/scrollprize/datasets/tree/surfaces/2um_032726). Source files use Blosc Zstd level 3 with byte shuffle. The two comparison columns use standard Zstd on the same uncompressed bytes. The final column includes the palette, header, CRC and padding.

| Array | Cubes | Source bytes | Zstd 3 | Zstd 19 | SPK1 bytes | Saved vs source |
|---|---:|---:|---:|---:|---:|---:|
| 0500p2_5217 | 16 | 193,328 | 194,625 | 102,286 | 30,780 | 84.08% |
| w023-w032 | 12 | 156,994 | 170,265 | 89,681 | 23,624 | 84.95% |
| w047-w059 | 12 | 199,198 | 220,331 | 119,408 | 29,450 | 85.22% |
| Total | 40 | 549,520 | 585,221 | 311,375 | 83,854 | 84.74% |

The [sample list](samples.csv) fixes exact paths and byte counts. For the first array, the first 16 chunks at stride 55 came from the first listing page, skipping metadata. For each subsequent array, 12 evenly spaced positions were taken from its first page of level 0 chunk keys. No chunks were rejected on the basis of achieved compression. The sample is geographically clustered and the arrays may share a source scroll. The totals are a reproducible feasibility test, with no claim of random sampling or generalisation. An independent check on different scrolls and annotation densities would be valuable.

## Using one chunk

Keep the array metadata and chunk keys with your own archive. Supply the original .zarray metadata. Work in a separate staging directory and keep the source untouched.

```sh
python3 zarr_chunk.py pack /path/to/0/.zarray /path/to/0/100.60.78 sample.spk
python3 zarr_chunk.py unpack /path/to/0/.zarray sample.spk restored.chunk
```

The adapter checks Zarr v2 metadata, rejects unsupported formats and refuses to overwrite a file. Restored Blosc streams can differ at the byte level from the original compressed file. The decoded labels must be identical. The archive is a sidecar, so point ordinary Zarr readers at the restored copies only.

For a raw 128 × 128 × 128 cube in C order (ZYX) with up to three distinct byte values, use the executable directly.

```sh
./surfacepack pack < labels.u8 > cube.spk
./surfacepack unpack < cube.spk > restored.u8
cmp labels.u8 restored.u8
```

## Method and tradeoffs

The codec orders the three classes by frequency and codes the two less frequent classes separately. It signals empty rows with a short row history. For occupied rows a binary arithmetic coder predicts each voxel from 12 already available neighbors along and across the sheet. The second pass skips coordinates already assigned by the first. Each cube starts with fresh adaptive counts. A CRC checks the reconstructed labels.

The median wall times in this run were 20.74 ms for encoding and 30.51 ms for decoding a block, including process startup and pipes. Use this when storage or transfer size matters more than repeated random reads. Dense noise, different annotations and small blocks can change the tradeoff. The prototype accepts trusted inputs and requires fixed dimensions. Before relying on a new array, verify a round trip on representative blocks. No training, changes to the upstream repository or hidden text interpretation are involved.

## Data and disclosure

The [Vesuvius Challenge surface label collection](https://scrollprize.org/data_datasets) provided the benchmark inputs. See the [data license](https://dl.ash2txt.org/LICENSE.txt) and any applicable institutional restrictions before downloading. The underlying datasets are not distributed here. Where applicable the source is EduceLab-Scrolls, Parsons et al. (2023), [Verifiable Recovery of Text from Herculaneum Papyri using X-ray CT](https://doi.org/10.48550/arXiv.2304.02084). The MIT license in this repository applies to the software and accompanying documentation only.

This independent contribution was developed and tested with AI assistance using OpenAI Codex. The measurements come from running the published code on the listed samples.

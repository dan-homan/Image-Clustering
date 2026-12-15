# Script Options

Command-line options for the two main scripts:

1. [`create_cclist.py`](#create_cclistpy) builds (and optionally edits) the clean component list for a source.
2. [`find_clusters.py`](#find_clusterspy) clusters those components and tracks the clusters over time.

Run either script with `-h` for a short summary. Options marked *flag* take no value; including them turns them on. This file describes `create_cclist.py` version 2026_12_15 and `find_clusters.py` version 2026_12_15.

*This script_options.md file was written primarily by Claude Code and then checked and edited by D. Homan*

## Common to both scripts

### Data location

`--root_data_dir` is the directory that *contains* `data/`, not `data/` itself. If it is not given, the scripts use the `MOJAVE_DATA` environment variable, then `ROOT_DATA`, and finally a default path written near the top of each script, which you should change for your own system.

Files are expected at

```
<root_data_dir>/data/<source>/<YYYY_MM_DD>/<source>.<band>.<YYYY_MM_DD>.icn.fits.gz    (image)
<root_data_dir>/data/<source>/<YYYY_MM_DD>/<source>.<band>.<YYYY_MM_DD>.icn.mod        (clean components)
```

Stokes Q and U files have the same names with `qcn` and `ucn` in place of `icn`. The directory above is for `u` band; `k` and `q` band data have their own directories (`Kdata/`, `Qdata/`) in place of `data/`.

### Typical sequence

From inside `example_project/`:

```bash
python ../src/create_cclist.py 1150+812 --root_data_dir . --ccfile_dir ./full_ccfiles
```

```bash
python ../src/create_cclist.py 1150+812 --root_data_dir . --ccfile_dir ./full_ccfiles --edit
```

```bash
python ../src/find_clusters.py 1150+812 --root_data_dir . --ccfile_dir ./full_ccfiles --results_dir ./Results --max_epoch 2026.0 --SigmaCut 7 --complex 2 --cpus 4 --make_plots --show_results
```

---

## create_cclist.py

```
python create_cclist.py source [options]
```

The script runs in one of three modes:

| Mode | Selected by | What it does |
| --- | --- | --- |
| Build | default | Reads the images and clean component files and writes a "full" file, `<source><band>.full.iqu_cc.<min_epoch>-<max_epoch>.npz`, plus a `.log` |
| Edit | `--edit` or `--re_edit` | Opens an interactive plot for removing components and writes an "edit" file, named the same way with `.edit.` in place of `.full.` |
| Drop epochs | `--drop_epochs` | Removes whole epochs from existing full and edit files |

An existing full file is never overwritten. To rebuild one, for example with a different `--flag_sigma`, delete or move it first.

### Source and data selection

| Option | Default | Description |
| --- | --- | --- |
| `source` | required | A source name such as `1150+812`; `All` for every source in the data directory; or, in build mode only, the name of a text file listing one source per line |
| `--band` | `u` | Observing band: `u`, `k` or `q` |
| `--root_data_dir` | see [above](#data-location) | Directory containing `data/` |
| `--ccfile_dir` | `./full_ccfiles` | Directory where the full and edit files are written and looked for. Created if needed |
| `--min_epoch` | `1994.0` | Earliest epoch to include (decimal year) |
| `--max_epoch` | `2200.0` | Latest epoch to include (decimal year) |
| `--min_Nepoch` | `5` | Minimum number of epochs a source must have in the epoch range to be processed or edited |
| `--cpus` | `1` | Number of sources to build in parallel. Only useful with `All` or a source list |

### Component selection

| Option | Default | Description |
| --- | --- | --- |
| `--flag_sigma` | `5.0` | Keep only components located where the Stokes I image is at least this many times the image noise. Q and U components must also be where the polarized intensity image is at least this many times its own noise |
| `--exclude_QU` | off (*flag*) | Leave out Stokes Q and U. By default they are included for each epoch that has them. The output name then contains `i_cc` rather than `iqu_cc`, and `find_clusters.py` must be run with `--include_QU False` to find it |
| `--cc_suffix` | `.icn.mod` | Ending of the clean component file names |
| `--image_suffix` | `.icn.fits.gz` | Ending of the image file names |

Q and U files are found by replacing `icn` with `qcn` and `ucn`, so both suffixes must contain `icn` for polarization to be included.

### Interactive editing

| Option | Default | Description |
| --- | --- | --- |
| `--edit` | off (*flag*) | Edit existing full files and save the results as edit files. With `All`, sources that already have an edit file are skipped. For a single source, **an existing edit file is replaced**, starting again from the full file |
| `--re_edit` | off (*flag*) | Continue editing existing edit files. New entries are added to the end of the log |

The log files record what was done during editing. With `All`, the script asks whether to continue after every 20 sources.

### Dropping epochs

| Option | Default | Description |
| --- | --- | --- |
| `--drop_epochs EPOCH [EPOCH ...]` | none | Remove one or more epochs, given as names (`2005_05_26`) or decimal years, from the full and edit files of a single source |

```bash
python create_cclist.py 1150+812 --ccfile_dir ./full_ccfiles --drop_epochs 2005_05_26 2007_06_03
```

- Put `source` before this option; otherwise it is read as another epoch.
- The original files are first copied to `<ccfile_dir>/dropped_epochs_backup/`, and the change is recorded in each log.
- If any requested epoch is in neither file, nothing is changed.
- It cannot be combined with `--edit` or `--re_edit`.
- `find_clusters.py` keeps its own copy of the component data, so use its `--refresh_data` option afterwards to pick up the change.

### MOJAVE-specific options

These need list files in a `hidden_source_epochs/` directory under the current directory, and the script exits if a needed list is missing. They are unlikely to be useful outside the MOJAVE program.

| Option | Default | Description |
| --- | --- | --- |
| `--check_hidden` | off (*flag*) | Leave out sources and epochs listed as hidden in the MOJAVE database. Existing files for *all* listed sources are moved to `<ccfile_dir>/hidden/` |
| `--skip_bk224` | off (*flag*) | Skip sources from the BK224 program (`u` band only). Their existing files are moved to `<ccfile_dir>/bk224/` |
| `--only_bk224` | off (*flag*) | Use `<ccfile_dir>/bk224/` as the file directory and, with `All`, process only BK224 sources (`u` band only) |

---

## find_clusters.py

```
python find_clusters.py source [options]
```

The script divides the epochs into overlapping time windows, fits a range of cluster numbers to each window, chooses the number of clusters (N) for each window, and matches clusters between windows to give each one a consistent ID.

Results are written to `<results_dir>/<source><band>_<min_epoch>-<max_epoch>/`. That directory also holds the saved window fits, the configuration and a working copy of the component data, all of which are reused by later runs.

**Options are not remembered between runs.** Include every non-default option on each command line. The script compares them with the saved configuration and recalculates when they differ; see [When results are recalculated](#when-results-are-recalculated).

### Source, data and output

| Option | Default | Description |
| --- | --- | --- |
| `source` | required | Source name, such as `1150+812` |
| `--band` | `u` | Observing band: `u`, `k` or `q` |
| `--root_data_dir` | see [above](#data-location) | Directory containing `data/`. The FITS images there are used for plotting |
| `--ccfile_dir` | `./full_ccfiles` | Directory with the files made by `create_cclist.py`. An edit file is used if there is one; otherwise the full file is loaded and the interactive component editor opens |
| `--results_dir` | current directory | Directory in which the source's results directory is created |
| `--min_epoch` | `1994.0` | Earliest epoch to include (decimal year) |
| `--max_epoch` | `2200.0` | Latest epoch to include (decimal year) |
| `--cpus` | `1` | Number of windows to fit in parallel. Fitting is the slow step, so use several if you can |

The epoch range is part of the results directory name, so changing it starts a separate set of results.

### Time windows

| Option | Default | Description |
| --- | --- | --- |
| `--window_Nepochs` | `9` | Number of epochs in each window. Use an odd number of 5 or more. `0` or less puts all epochs in a single window |
| `--maxGap` | `2.0` | Longest gap, in years, allowed between neighboring epochs in a window |

One window is centered on each epoch where possible. If a full window does not fit, smaller ones down to 5 epochs are tried. Any epoch still not covered by a window is fit on its own.

### Clustering

| Option | Default | Description |
| --- | --- | --- |
| `--method` | `KMeans` | Clustering method: `KMeans` assigns each component to one cluster; `GMM` (Gaussian mixture model) can share a component between clusters |
| `--min_clusters` | `1` | Smallest number of clusters to fit in each window |
| `--max_clusters` | `16` | Largest number of clusters to fit in each window |
| `--complex` | `3.0` | Balance between fit quality and number of parameters when choosing N. Larger values favor more clusters; see below |
| `--SigmaCut` | `0.0` | Leave out components more than this many standard deviations from their cluster's center. At most 3% of components are removed at a time. `0` turns this off |
| `--EGauss` | `True` | `True` allows elliptical Gaussian clusters where there are enough components; `False` makes all clusters circular |
| `--include_QU` | `True` | `True` includes Stokes Q and U; `False` leaves them out. Use `False` with files made by `create_cclist.py --exclude_QU` |
| `--StokesQU_weight` | `1e-9` | Weight of Q and U components relative to Stokes I. The tiny default means they are assigned to clusters, and so give cluster polarization, without affecting the clustering |

The initial N for each window is the one with the lowest value of

```
BIC* = k ln(Ndata) + complex * Ndata * <d^2> / <beam^2>
```

where `k` is the number of fitted parameters, `<d^2>` the mean squared distance of components from their cluster centers, and `<beam^2>` the mean squared beam size.

### Identifying the core

The core is cluster 0 and is the reference position for all the other clusters.

| Option | Default | Description |
| --- | --- | --- |
| `--coreIDMethod` | `JetEnd` | `JetEnd` takes the cluster at the end of the jet, opposite the most distant cluster; `Center` takes the cluster closest to the map center, or to the positions chosen with `--set_core` |
| `--JetDir` | none | Jet direction on the sky in degrees, from north through east. With `JetEnd`, the core is then the cluster farthest back along this direction |
| `--set_core` | off (*flag*) | Choose the approximate core position in each epoch interactively. Sets `--coreIDMethod` to `Center` |

Positions chosen with `--set_core` are saved with the working copy of the component data and used in all later runs. On those runs, include either `--set_core` or `--coreIDMethod Center` so the method still matches. To choose the positions again, use `--set_core --refresh_data --recalc_fits`; without `--recalc_fits`, windows that were already fit keep their old positions.

### Matching clusters between windows

Clusters in different windows are considered the same if they agree, at the same epoch, within all three of these limits. Smaller values are stricter.

| Option | Default | Description |
| --- | --- | --- |
| `--flux_match` | `0.15` | Maximum difference in log10(flux density) |
| `--pos_match` | `0.1` | Maximum separation, as a fraction of the sum of the two clusters' FWHM sizes. The resulting limit is always kept between 0.1 and 1 beam FWHM |
| `--area_match` | `0.3` | Maximum difference in log10(cluster area) |

### Choosing N and editing

| Option | Default | Description |
| --- | --- | --- |
| `--editN` | off (*flag*) | Review and change N for each window interactively. Also opens the results plots, as with `--show_results` |
| `--N_win_file` | none | JSON file of N values to use for particular windows; a non-interactive alternative to `--editN` |
| `--import_N_labels` | none | Take the starting N values and cluster IDs from this merged results CSV file rather than the one in the results directory. The windows should cover the same epochs |
| `--editCC` | off (*flag*) | Open the interactive component editor on the working copy of the data. Windows whose data change are fit again |
| `--refresh_data` | off (*flag*) | Replace the working copy of the component data with a fresh one from `--ccfile_dir` |

Changing N for a window discards its previous cluster IDs, which are then found again by matching.

An `--N_win_file` labels windows by first and last epoch, to two decimal places as in the `cluster_fits/` file names. Comments are optional, and windows not listed keep their current N:

```json
{
  "choices": {
    "1999.56-2004.63": 6,
    "1999.56-2005.40": {"N": 5, "comment": "outer cluster was split"}
  }
}
```

The script stops if a label matches no window or if N is outside the range `--min_clusters` to `--max_clusters`.

### Recalculating

By default, a new run reuses saved fits, N values, cluster IDs and manual edits.

| Option (all *flags*) | Window fits | N values | Cluster IDs |
| --- | --- | --- | --- |
| none | keep | keep | keep |
| `--recalc_IDs` | keep | keep | **redo** |
| `--recalc_N` | keep | **redo** | **redo** |
| `--recalc_fits` | **redo** | keep | keep where possible |
| `--recalc_all` | **redo** | **redo** | **redo** |

`--recalc_coreIDs` (*flag*) matters only when cluster IDs are redone. Normally `--recalc_IDs` keeps the core chosen for each epoch in the previous results; adding `--recalc_coreIDs` lets the core be identified again. It is turned on automatically by `--recalc_N`, `--recalc_fits` and `--recalc_all`.

Manual changes to the `robust` and `use_in_fit` settings are carried over wherever a cluster can still be matched to the previous results, even when recalculating.

#### When results are recalculated

Some changes on the command line trigger a recalculation without any of these flags:

| If this differs from the saved configuration | Then |
| --- | --- |
| `--complex` | N values and cluster IDs are redone |
| `--pos_match`, `--flux_match`, `--area_match` | Cluster IDs are redone |
| `--min_clusters`, `--max_clusters`, `--window_Nepochs`, `--maxGap`, `--method`, `--SigmaCut`, `--EGauss`, `--include_QU`, `--StokesQU_weight`, `--coreIDMethod`, `--JetDir` | You are asked whether to recalculate **everything**; answering no ends the run |
| The component data in a window | That window is fit again |

### Viewing and saving results

| Option | Default | Description |
| --- | --- | --- |
| `--show_results` | off (*flag*) | Open interactive plots of the results, where clusters can also be edited before saving |
| `--make_plots` | off (*flag*) | When results are saved, also make `summary_plots.pdf` and `epoch_overplots.mp4`. The movie requires `ffmpeg` and can take some time |
| `--colorImages` | off (*flag*) | Show images in color rather than as contours |
| `--flux_threshold` | `0.0` | Leave clusters with a median flux density (Jy) below this out of the interactive plots. Saved results are not affected |
| `--save_alt_model NAME` | none | Save this run as an alternative model, `alt_models/alt_model_NAME_*`, leaving the main results alone. An existing alternative model with the same name is overwritten |
| `--dont_confirm` | off (*flag*) | Save changed results, and recalculate everything when changed settings require it, without asking |
| `--print_diag` | off (*flag*) | Print extra diagnostic information |
| `--mySQL_ID` | none | User ID for loading `u` band results into the MOJAVE project's database; not useful outside the project. The connection is set by the environment variables `MYSQLHOST`, `MYSQLUSER`, `MYSQLDB` and `MYSQLPASS` (you are asked for the password if it is not set), and the `sqlalchemy` and `pymysql` packages are required. **With `--dont_confirm`, existing clustering entries for that source and user are deleted and replaced without asking** |

If the results differ from those already saved, the script asks whether to save them and, if not, whether to save them as an alternative model. Previous results are moved to `backups/` first. Results from the first run for a source are always saved.

With both `--dont_confirm` and `--save_alt_model`, the script stops with an error if changed settings call for recalculating everything, because that would delete the window fits used by the main results.

### Output files

| File | Contents |
| --- | --- |
| `*.merged_win_results.csv` | Main results: one row per cluster per epoch |
| `*.merged_win_results.plotdata.npz` | Epoch information and labeled components, for plotting |
| `*.edit.iqu_cc.*.npz` | Working copy of the component data |
| `config_win.json` | Options used (`config.json` if all epochs are in one window) |
| `run_string.txt`, `history.txt` | Most recent saved command, and a record of all saved runs |
| `cluster_fits/` | Saved fits for each window |
| `backups/`, `alt_models/` | Previous results and alternative models |
| `*.summary_plots.pdf`, `*.epoch_overplots.mp4` | Plots made with `--make_plots` |

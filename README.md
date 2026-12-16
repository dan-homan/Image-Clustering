# Image-Clustering
Code for clustering astronomical images which change over time, developed for Very Long Baseline Interferometry applications.  The code defaults to clustering CLEAN components, but can be adapted to work on image pixels instead.

## Project Structure

| Directory                        | File               | Description                                                  |
| -------------------------------- | ------------------ | ------------------------------------------------------------ |
| `src/`                           |                    | Source scripts                                               |
|                                  | `cluster_code.py`  | Core library — clustering algorithms, clean component extraction, interactive editing, motion fitting, and plotting utilities |
|                                  | `find_clusters.py` | Main entry point — runs the full clustering pipeline on a single source |
|                                  | `create_cclist.py` | Data preparation — generates clean component lists from FITS images and corresponding clean component files for one or all sources |
| `example_project/`               |                    | Directory with example data and results                      |
| `example_project/data`           |                    | Example Data on S5 1150+81                                   |
| `example_project/full_ccfiles`   |                    | Empty, ready for example run                                 |
| `example_project/Results`        |                    | Empty, ready for example run                                 |
| `example_project/example_output` |                    | Results of completed example run                             |

## Python Dependencies

| Package        | Version here | Used for                                           |
| -------------- | ------------ | -------------------------------------------------- |
| `numpy`        | 2.5.0        | Arrays and calculations                            |
| `scipy`        | 1.18.0       | Statistics and image processing                    |
| `matplotlib`   | 3.11.0       | Plots and interactive windows                      |
| `pandas`       | 3.0.3        | Results tables                                     |
| `astropy`      | 8.0.0        | FITS images, coordinates and times                 |
| `scikit-learn` | 1.8.0        | KMeans clustering                                  |
| `joblib`       | 1.5.3        | Parallel processing                                |
| `colormaps`    | 0.4.2        | One extra color map for plotting                   |
| `sqlalchemy`   | 2.0.51       | MOJAVE database option only, but must be installed |
| `PyQt5`        | 5.15.11      | Plot windows                                       |

**Needed only for some options**

- **`ffmpeg`:** a separate program, not a Python package, that makes the movie for `--make_plots`.
- **`pymysql`** (1.2.0): needed only for `--mySQL_ID`, so most users can skip it.



## Example Run

Note that we have moved the final results of this example run to `example_project/example_output`, leaving the `example_project/Results` and `example_project/full_ccfiles` ready for a fresh run.

#### The Data

For this example, we use  [MOJAVE](https://www.cv.nrao.edu/MOJAVE/) program data for S5 1150+81.   The data is ordered the same heirachy we use within the MOJAVE program:  `data/<source-name>/<epoch-name>/<files>`.    Where the `<files>` are the naturally weighted FITS image and the clean component model file produced by the Difmap program.

*NOTE: To use another directory/file-name structure or to use another clean component format or even just pixels from the FITS image themselves, one would need to modify the relevant functions in clustering_code.py*

#### The Scripts

`src/create_cclist.py`

This script will find all the FITS files and associated clean component lists for a given source (or optionally "All" sources in the data directory), and it will then construct a set of data-structures with the clean components to be clusters and epoch specific information needed by the algorithms.   A second run with the `--edit` option will take that original "full" data structure and allow visual editing, saving an "edit" version along with a log file of the editing.  [The full options for the script can be reviewed here](script_options.md).

`src/find_clusters.py`

This script manages the process of finding the clusters and has options for reviewing and/or editing the results of the clustering.  New versions of the clustering results are only saved if they differ from the previous run, and then the user is asked if they wish to save the new results (unless `--dont_confirm` is specified.   [The full options for the script can be reviewed here](script_options.md).

#### A Run Through

This set of commands are all issued from the `example_project` directory.   Steps are as follows:

1. Build the list of clean components to be clustered

   ```bash
   python ../src/create_cclist.py 1150+812 --root_data_dir . --ccfile_dir ./full_ccfiles
   ```

   which creates two files:

   `full_ccfiles/1150+812u.full.iqu_cc.1994.00-2200.00.npz`

   `full_ccfiles/1150+812u.full.iqu_cc.1994.00-2200.00.log`

2. Edit the clean component list we just made.

   ```bash
   python ../src/create_cclist.py 1150+812 --root_data_dir . --ccfile_dir ./full_ccfiles --edit
   ```

   which creates 'edit' versions of the two files above.

3. Run the clustering with defaults.    ***Note**: only use `--cpus` <= the number you have.*

   ```bash
   python ../src/find_clusters.py 1150+812 --root_data_dir . --band u --results_dir ./Results/ --ccfile_dir ./full_ccfiles/ --cpus 20 --SigmaCut 7 --min_epoch 1994.0 --max_epoch 2026.0 --maxGap 2.0 --coreIDMethod JetEnd --max_clusters 16 --complex 3 --make_plots --show_results
   ```

   The first run takes awhile because it computes all possible number of clusters in each clustering window.  Subsequent runs will skip this step unless some change to the the options requires it.

   When the run finishes, you can look a the clustering in each epoch, and review plots vs. time, etc...<img src="./images_for_readme/FirstRun_ImageOverlay.png" alt="FirstRun_ImageOverlay" style="zoom:33%;" />

   <img src="./images_for_readme/Distance_v_Time_Complex3.png" alt="Distance_v_Time_Complex3" style="zoom:50%;" />

   However, from the above plot *and* reviewing the images in all the epochs, the number of clusters used in the middle epochs seems larger than necessary in several epoch windows.  We can reduce them as follows:

4. Re-run the clustering with `--complex 2.0` which changes the balance between model complexity and goodness-of-fit in the BIC* calculation and will reduce the number of clusters in some epochs.

   ```bash
   python ../src/find_clusters.py 1150+812 --root_data_dir . --band u --results_dir ./Results/ --ccfile_dir ./full_ccfiles/ --cpus 20 --SigmaCut 7 --min_epoch 1994.0 --max_epoch 2026.0 --maxGap 2.0 --coreIDMethod JetEnd --max_clusters 16 --complex 2 --make_plots --show_results
   ```

   which results in a more sensible result over time:

   <img src="./images_for_readme/Distance_v_Time_Complex2.png" alt="Distance_v_Time_Complex2" style="zoom:50%;" />

   However there still may be a few epoch windows where the automatic BIC* recommended number of clusters is a bit too large or small.   We can address that with interactive editing as follows:

5. Re-run the clustering with `--editN` which will allow interactive editing the number of clusters in each epoch window.   Here is the interface:

   <img src="./images_for_readme/EditN_Interface.png" alt="EditN_Interface" style="zoom:50%;" />

   Arrow keys [up/down] change the number of clusters,  [right/left] changes which epoch window we are working on.   Press "Q" or otherwise quit the window when you are done, and the script will ask you to approve the change in the cluster number in each epoch window, e.g.

   ```
   Previous Ncluster values found:[5 4 4 4 5 5 6 6 6 6 5 5 5 5 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 7 7 6 6 6]
   [1997.4141 2002.4517 2003.3498 2004.6311 2004.7953 2005.3977 2005.7262
    2005.8768 2006.4517 2007.4182 2008.6968 2009.9589 2010.4846 2010.7091
    2010.961  2011.5332 2012.4805 2012.9076 2013.5537 2013.9535 2015.0459
    2015.8973 2016.6037 2017.3949 2017.8795 2018.5147 2019.0486 2019.4894
    2019.9959 2020.4339 2021.0281 2021.6988 2022.1478 2022.742  2023.4949
    2024.0726 2024.4175]
   Original N_win:
   [5 4 4 4 5 5 6 6 6 6 5 5 5 5 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 7 7 6 6 6]
   Edited N_win:
   [5 5 5 5 5 5 6 6 6 6 5 5 5 5 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 6 7 7 7 7 7]
   Keep edited values? [Y]/n: 
   ```

   After accepting the change, the script will try to recalculate the cross-identifications in the windows that were revised:

   <img src="./images_for_readme/Distance_v_Time_Complex2-EditN.png" alt="Distance_v_Time_Complex2-EditN" style="zoom:50%;" />

   The cross-identification process is conservative, so a user may wish to do additional cross-identification manually.   This can be done in `--show_results` mode as follows:

6. Re-run the clustering to examine the results and do interactive editing (if desired) of the cross-identifications, etc.

   ```bash
   python ../src/find_clusters.py 1150+812 --root_data_dir . --band u --results_dir ./Results/ --ccfile_dir ./full_ccfiles/ --cpus 20 --SigmaCut 7 --min_epoch 1994.0 --max_epoch 2026.0 --maxGap 2.0 --coreIDMethod JetEnd --max_clusters 16 --complex 2 --make_plots --show_results
   ```

   Again, because the parameters of the fit have not changed, the algorithm should simply reload the previous results and bring up the plots.   In the properties vs. time window, the user can "shift+click" to pick one or more clusters and then use the command line window to make changes, as follows:

   ```
   --------------------------------------------------------------
   -----------------------
   Overplot window keys:
   -----------------------
   n OR right arrow = show next epoch
   b OR left arrow = show previous epoch
   -----------------------
   Multiplot window keys:
   -----------------------
   shift + click = select cluster under cursor
                 -> works in position or flux vs. time figures
                 -> selections are toggled on/off by repeating
   i = change the ID of all selected clusters
       -> will ask for a new cluster ID in the console window
   a = change ID of all clusters with the selectedID to a new value
       -> will ask for a new cluster ID in the console window
       -> only a single point can be selected at a time for this operation
   u = toggle the use_in_fit flag for the selected points
   r = toggle the robust flag for the selected clusterIDs
       -> will change robustness for these clusterIDs in all epochs
   b = show Tb
   v = show vector speeds
   p = show polarization, if available
   --------------------------------------------------------------
   ```

   After running this operation to make sensible cross-identifications, we quit the window and are asked if we want to save the results.    Here is the final verison:

   <img src="./images_for_readme/Distance_v_Time_Final_plot.png" alt="Distance_v_Time_Final_plot" style="zoom:50%;" />

## Note on Generative AI

Most of this code-base was written by human developers over the course of several years as this idea became a reality; however, as generative AI tools became more reliable, the authors used them initially for code completion and interactive code generation in some places.  In the months leading up to this release, generative AI, specifically [Claude Code](https://claude.com/product/claude-code), has also been used in agentic mode to directly update, modify, and extend the code and documentation as guided and checked by the human developers.  

*Note that the interactive, web-based "[Clustering Review](https://github.com/dan-homan/Clustering_Review)" software project, designed to simplify review/editing of clustering results within the [MOJAVE](https://www.cv.nrao.edu/MOJAVE/) program, was coded entirely by Claude Code guided by the human developer.*

#!/usr/bin/env python
# coding: utf-8

#-------------------------------------------------------------------
# create_cclist.py    by Dan Homan,  homand@denison.edu
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
#-------------------------------------------------------------------
# A python script for generating a list of clean components (CCs) 
# in the right format for clustering.  
#
# Usage: python create_cclist.py -h  to see options.
#

VERS='2026_12_15b'  # Version of this script, to be updated with each edit. See change log below.

#-------------------------------------------------------------------
# Change Log
#
# 2025-06-20:
#  - Initial version created. Changes from this point are documented in
#    cluster_code_changelog.txt
# 

#-------------------------------------------------------------------
# Import Libraries Needed
#

import shutil
import time

import numpy as np
import matplotlib.pyplot as plt
plt.rcParams['figure.dpi'] = 150
import pandas as pd
import os 
import glob
import sys
import argparse
import time
from contextlib import redirect_stdout


from joblib import Parallel, delayed
import cluster_code as cl

#
CLVERS = cl.setup_cluster_code()
#
#
# Set the "MOJAVE_DATA" environment variable to define data directory
#   
if 'MOJAVE_DATA' not in os.environ:
    print("MOJAVE_DATA environment variable not set., Trying ROOT_DATA...")
    if 'ROOT_DATA' in os.environ:
        root_data_dir = os.environ['ROOT_DATA']
        print("Using ROOT_DATA environment variable for data path:", root_data_dir)
    else:
        # Default path if neither environment variable is set
        # Note: Change this to your own default path as needed
        root_data_dir = "/Users/homand/Dropbox/Research/MOJAVE_data/MOJAVE_Data_Shared/"
        print("Warning: MOJAVE_DATA environment variable not set, using default path.", root_data_dir)
else:
    root_data_dir = os.environ['MOJAVE_DATA']

#
# Only execute the following code if run as a script
#
if __name__ == "__main__":
    #-------------------------------------------------------------------
    # Define the arguments used by this script
    #
    parser = argparse.ArgumentParser(description="A script to find clusters of points in an image and model a series of images over time.")
    parser.add_argument("source", help="Source name, can serve as base for uvfile name and output files. If 'All' then process all sources for that band. If it is a valid filename, all sources listed in the file, one per line, will be processed")
    parser.add_argument("--band", help="Band [u,k,q], default=u", default="u")
    parser.add_argument("--root_data_dir", help="root data directory, default=MOJAVE_DATA environment variable", 
                        default=root_data_dir)
    parser.add_argument("--min_epoch", help="minimum epoch to include in analysis, default=1994.0", 
                        type=float, default=1994.0)
    parser.add_argument("--max_epoch", help="maximum epoch to include in analysis, default=2200.0", 
                        type=float, default=2200.0)
    parser.add_argument("--exclude_QU", help="Prevent QU data from being added to component list, default=False", 
                        action='store_true',default=False)
    parser.add_argument("--ccfile_dir", help="Directory for resulting cc files, default=./full_ccfiles", 
                        default="./full_ccfiles")
    parser.add_argument("--flag_sigma", help="Significance cutoff for locations in Stokes I image to allow cclean components, default=5.0", 
                        type=float,default=5.0)
    parser.add_argument("--cpus", help="Number of cpus to use, default=1", default=1, type=int)
    parser.add_argument("--check_hidden", help="Check if any epochs, or source entirely is \"hidden\" in MOJAVE database, default=False", action='store_true', default=False)
    parser.add_argument("--skip_bk224", help="Skip bk224 sources, default=False", action='store_true', default=False)
    parser.add_argument("--only_bk224", help="Process only bk224 sources, default=False", action='store_true', default=False)
    parser.add_argument("--min_Nepoch", help="Minimum number of epochs required for a source to be processed, default=5", type=int, default=5)
    parser.add_argument("--edit", help="Interactively edit existing \"full\" ccfiles in specified ccfile_dir, will skip sources with existing \"edit\" versions, default=False", action='store_true', default=False)
    parser.add_argument("--re_edit", help="Interactively re-edit existing \"edit\" ccfiles in specified ccfile_dir, default=False", action='store_true', default=False)
    parser.add_argument("--drop_epochs", nargs='+', metavar="EPOCH", default=None,
                        help="Drop one or more epochs (YYYY_MM_DD names or decimal epoch values) from the existing "
                             "\"full\" and/or \"edit\" ccfiles of a single source in ccfile_dir; both are modified "
                             "if both exist. Originals are copied to ccfile_dir/dropped_epochs_backup/ and the "
                             "operation is appended to each .log file. Never creates new ccfiles. default=None")
    #parser.add_argument("--use_pixels", help="Use pixels in FITS images instead of clean components, default=False", action='store_true', default=False)
    parser.add_argument("--cc_suffix", help="Suffix for clean component files, default=.icn.mod",default=".icn.mod")
    parser.add_argument("--image_suffix", help="Suffix for image files, default=.icn.fits.gz",default=".icn.fits.gz")
    #parser.add_argument("--pixel_std_image_suffix", help="Suffix for pixel std. image files, required with --use_pixels, default=None",default=None)

    args = parser.parse_args()
    config = vars(args)
    #
    # Pixel options are disabled, not ready for production use.  If re-enabled:
    #  pixel selection needs the pixel std. images (only matters when building full files)
    #if (config['use_pixels'] and config['pixel_std_image_suffix'] is None
    #        and not (config['edit'] or config['re_edit'] or config['drop_epochs'])):
    #    parser.error("--use_pixels requires a second image giving the standard deviation of each pixel; "
    #                 "specify it with --pixel_std_image_suffix")
    
    print("--------------------------------------------------")
    print("create_cclist.py version: {0}".format(VERS)) 
    print("cluster_code.py version: {0}".format(CLVERS))   
    print("--------------------------------------------------")
    print("Generating a full cc file with the following config:")
    print("--------------------------------------------------")
    print(pd.DataFrame(config.items(),columns=['Variable','Value']))
    print("--------------------------------------------------")

    #-------------------------------------------------------------------
    # Run the clustering code
    #

    #
    # define quantities for this run
    #
    source = config["source"]  # Source name, e.g., "3C273"
    #
    band = config["band"]  # Band, e.g., "u", "k", "q"
    if band not in ['u','q','k']:
        if band in ['U','K','Q']:
            band = band.lower()  # Ensure band is lowercase
            config["band"] = band
        else:
            print("Band must be one of 'u', 'k', or 'q'.")
            sys.exit(1)
    #
    root_data_dir = config["root_data_dir"]  # Root data directory
    if not root_data_dir.endswith('/'):
        root_data_dir += '/'
        config["root_data_dir"] = root_data_dir
    # 
    min_epoch = config["min_epoch"]  # Minimum epoch to include in analysis
    max_epoch = config["max_epoch"]  # Maximum epoch to include in analysis
    #
    include_QU = not(config["exclude_QU"])    # Include QU data in ccdata
    if include_QU:
        print("Including QU data, where available, in ccdata. NOTE: file suffices must include icn for I, qcn for Q, ucn for U.")

    #
    # setup filenames
    #
    ccfile_dir = config["ccfile_dir"]  # Directory for full ccfiles files
    if ccfile_dir is None: 
        ccfile_dir = './'
    elif not ccfile_dir.endswith('/'):
        ccfile_dir += '/'
    if not os.path.exists(ccfile_dir):
        os.makedirs(ccfile_dir)
        print(f"Directory '{ccfile_dir}' created.")
 
    #
    # Check for hidden sources and epochs in the MOJAVE database if requested, and read those in to use for 
    #  filtering during editing.
    #
    hidden_sources = []
    hidden_epochs = []
    if config['check_hidden']:
        # Read hidden sources from hidden_source_epochs/hidden_sources.lst
        hidden_sources_file = "hidden_source_epochs/hidden_sources.lst"
        if os.path.exists(hidden_sources_file):
            with open(hidden_sources_file, 'r') as f:
                hidden_sources = [line.strip() for line in f if line.strip()]
            #print(f"Hidden sources from {hidden_sources_file}:\n", hidden_sources)
        else:
            print(f"Hidden sources file not found: {hidden_sources_file}")
            exit(0)
        for hidden_source in hidden_sources:
            print(f"Source {hidden_source} is listed as hidden in the MOJAVE database, moving to \"hidden\" subdirectory.")
            # Move any files to the hidden subdirectory
            hidden_dir = ccfile_dir+"hidden"
            if not os.path.exists(hidden_dir):
                os.makedirs(hidden_dir)
            for mfile in glob.glob("{ccfile_dir}{source_name}*".format(ccfile_dir=ccfile_dir, source_name=hidden_source)):
                print(f"Moving {mfile} to {hidden_dir}/")
                shutil.move(mfile, hidden_dir)
        # Read hidden epochs from hidden_source_epochs/hidden_epochs.lst
        hidden_epochs_file = "hidden_source_epochs/hidden_epochs.lst"
        if os.path.exists(hidden_epochs_file):
            hidden_epochs = []
            with open(hidden_epochs_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        sname, sepoch = line.split('/')
                        hidden_epochs.append((sname, sepoch))
            #print(f"Hidden epochs from {hidden_epochs_file}:\n", hidden_epochs)
        else:
            print(f"Hidden epochs file not found: {hidden_epochs_file}")
            exit(0)

    #
    # Sources whose listed hidden epochs were added specially and are normally KEPT.
    #  With --check_hidden, the user is asked before those epochs are dropped from
    #  them; the default (Enter, or no terminal to ask on) is to keep them.
    #
    PROTECTED_HIDDEN_SOURCES = {
        '0506+056': "its hidden epochs (2017_10_19, 2017_11_10) were added specially and belong in its data",
    }
    hide_decisions = {}   # ask at most once per source in a run

    def epochs_to_hide_for(source_name):
        #
        # The hidden epochs to drop from source_name: none without --check_hidden;
        #  for a protected source, only if the user says yes.
        #
        if not config['check_hidden']:
            return []
        eps = [se[1] for se in hidden_epochs if se[0] == source_name]
        if not eps or source_name not in PROTECTED_HIDDEN_SOURCES:
            return eps
        if source_name not in hide_decisions:
            print("**************************************************")
            print("{0} is a protected source: {1}.".format(source_name, PROTECTED_HIDDEN_SOURCES[source_name]))
            print("--check_hidden would drop these epochs from it:", eps)
            try:
                response = input("Drop these hidden epochs from {0}? (y/N) ".format(source_name)).strip().lower()
            except EOFError:
                response = ''
                print("(no terminal to ask on; keeping them)")
            hide_decisions[source_name] = response in ['y', 'yes']
            print("{0} hidden epochs of {1}.".format("Dropping" if hide_decisions[source_name] else "Keeping", source_name))
            print("**************************************************")
        return eps if hide_decisions[source_name] else []

    def full_cc_name(source_name):
        # Base name (no .npz) of the full cc file process_source writes for source_name
        save_cc_name = ccfile_dir + source_name + band + ".full.i_cc"
        if include_QU:
            save_cc_name = save_cc_name.replace(".i_cc",".iqu_cc")
        return save_cc_name + ".{0:.2f}-{1:.2f}".format(min_epoch,max_epoch)

    # Skip special BK224 sources if requested, moveing any files to a bk224 subdirectory.
    bk224_sources = []
    if (config['skip_bk224'] or config['only_bk224']) and band == 'u':
        bk224_sources_file = "hidden_source_epochs/bk224_allUsources.lst"
        if os.path.exists(bk224_sources_file):
            with open(bk224_sources_file, 'r') as f:
                bk224_sources = [line.strip() for line in f if line.strip()]
            print(f"Skipping BK224 sources from {bk224_sources_file}:\n", bk224_sources)
        else:
            print(f"BK224 sources file not found: {bk224_sources_file}")
            exit(0)
        if config["skip_bk224"]:
            for bk224_source in bk224_sources:
                print(f"Source {bk224_source} is a BK224 source, skipping as requested, moving sources files to bk224 subdirectory.")
                # Move any files to the bk224 subdirectory  
                bk224_dir = ccfile_dir+"bk224"
                if not os.path.exists(bk224_dir):
                    os.makedirs(bk224_dir)
                for mfile in glob.glob("{ccfile_dir}{source_name}*".format(ccfile_dir=ccfile_dir, source_name=bk224_source)):
                    print(f"Moving {mfile} to {bk224_dir}/")
                    shutil.move(mfile, bk224_dir)
        if config["only_bk224"]:
            ccfile_dir = ccfile_dir+"bk224/"
            if not os.path.exists(ccfile_dir):
                os.makedirs(ccfile_dir)
            print(f"Processing only BK224 sources, looking for existing source files in {ccfile_dir} and saving results to {ccfile_dir}.")

    #
    #
    def process_source(source_name, epochs_to_hide=[]):
        #
        # epochs_to_hide comes from epochs_to_hide_for(), worked out in the main
        #  process because the joblib workers cannot ask the user anything.
        #
        print("Processing data for source: {0}".format(source_name))
        save_cc_name = full_cc_name(source_name)
        #
        cwd = os.getcwd()
        #
        # Do we need to process clean components for this case?
        #
        if os.path.exists(save_cc_name+".npz"):
            print("Full CC file exisits: {0}".format(save_cc_name+".npz"))
        else:
            # Record the processing in a log file for this source
            log_file = save_cc_name + ".log"
            lfile = open(log_file, 'w')
            #
            # Process clean components to create the full cc file
            #
            print("# Processing data for source: {0}".format(source_name), file=lfile)
            #if config['use_pixels']:
            #    print("# Using pixels in FITS images instead of clean components to create the full cc file.", file=lfile)
            #else:  
            print("# Using clean components to create the full cc file.", file=lfile)
            #
            full_epoch_info, full_ccdata = cl.get_source(source_name, band, 
                                            directory=root_data_dir,
                                            cc_suffix = config['cc_suffix'],
                                            image_suffix = config['image_suffix'],
                                            flag_sigma = config['flag_sigma'],
                                            show_plot=False,
                                            flag_cutoff=0.0,
                                            core_correct=False,
                                            include_QU=include_QU,
                                            sfile=save_cc_name,
                                            min_epoch=min_epoch,
                                            max_epoch=max_epoch,
                                            min_Nepoch=config['min_Nepoch'],
                                            logfile=lfile,
                                            epochs_to_hide=epochs_to_hide,
                                            #use_pixels=config['use_pixels'],
                                            #pixel_std_image_suffix=config['pixel_std_image_suffix']
                                            )
            #
            os.chdir(cwd)  # Change back to the original directory after processing
            lfile.close()
            time.sleep(0.5)  # Sleep briefly to ensure log file is written before moving on

    
    #
    #
    def edit_source(ccfile, source_name, epochs_to_hide=[]):
        #
        # setup the name for the edited cc file, if needed
        save_cc_name = ccfile.replace(".full.",".edit.")
        #
        # Do we need to process clean components for this case?
        #. --> always process if only a single source was specified or re_edit is True
        #
        if os.path.exists(save_cc_name) and source == "All" and config['re_edit'] is False:
            print("Edited CC file exisits: {0} , skipping".format(save_cc_name))
        else:
            log_file = save_cc_name.replace(".npz",".log")
            if config['re_edit']:
                mode = 'a'
            else:
                mode = 'w'
            with redirect_stdout(open(log_file, mode)):
                print("----------------------------------------------")
                print("Editing source: {0}".format(source_name))
                #
                # check for a CC file for this source we can edit...
                #
                filematches = glob.glob(ccfile)
                if len(filematches) > 0:
                    if len(filematches) == 1:
                        print("CC file exisits!\nLoading {0} ...".format(filematches[0]))
                        cc_npzfile = np.load(filematches[0],allow_pickle=True)
                        if ".full." in ccfile:
                            input_epoch_info = cc_npzfile['full_ep_info']
                            input_ccdata = cc_npzfile['full_data']
                        elif ".edit." in ccfile:
                            input_epoch_info = cc_npzfile['epoch_info']
                            input_ccdata = cc_npzfile['ccdata']
                        else:
                            print("Filename pattern unrecognized as full or edit ccfile:{0}".format(ccfile))
                            exit(0)
                    else:
                        print("Multiple matching CC files:", filematches)
                        exit(0)
                else:
                    print("No CC files matching pattern: {0}".format(ccfile))
                    exit(0)
                
                #
                # Select epochs to include in analysis, drop flagged cc points as well
                #
                ccdata, epoch_info, core_pos_temp = cl.select_epoch_range(input_ccdata, input_epoch_info, min_epoch, max_epoch)
                # NOTE: no core_positions are expected here, just a dummy variable at this point
                
                # If requested, remove any epochs that are listed as hidden in the MOJAVE database for this source before editing.
                for epoch_to_hide in epochs_to_hide:
                    if epoch_to_hide in epoch_info["epoch_name"]:
                        print(f"Hiding epoch {epoch_to_hide} for source {source_name} as listed in MOJAVE database, removing cc points from this epoch before editing.")
                        # cc rows carry the decimal epoch value, not the name, so match on epoch_val
                        hide_vals = epoch_info['epoch_val'][epoch_info['epoch_name'] == epoch_to_hide]
                        for hide_val in hide_vals:
                            ccdata = ccdata[~np.isclose(ccdata['epoch'], hide_val, rtol=0.0, atol=1e-6)]
                        epoch_info = epoch_info[epoch_info['epoch_name'] != epoch_to_hide]
                # Check if we have enough epochs to proceed with editing
                if len(np.unique(ccdata['epoch'])) < config['min_Nepoch']:
                    print("Too few epochs in the specified epoch range ({0:.2f} to {1:.2f}) for source {2} in ({3}).".format(min_epoch, max_epoch, source_name, ccfile))
                    return 0
                else:
                    #
                    # Visually edit the ccdata and keep a log updated
                    #  --> actual log update is through capturing stdout see above.
                    #
                    run_history = []
                    ccdata, points_flagged = cl.edit_ccdata(ccdata,run_history=run_history)
                    #
                    # Save the results so we don't have to edit again...
                    #
                    if len(ccdata) == len(input_ccdata) and config['re_edit']:
                        print("No changes to {0}".format(save_cc_name))
                    else:
                        np.savez_compressed(save_cc_name.replace(".npz",""),
                                full_cc_file=filematches[0],
                                ccdata=ccdata,epoch_info=epoch_info,
                                allow_pickle=True)
                        print("Saved: {0}".format(save_cc_name))
                    return 1
    
    #
    #
    def drop_epochs_from_source(source_name, epochs_requested):
        #
        # Remove whole epochs from the existing full and/or edit ccfiles of one source.
        # Every other array in each npz is kept as is; only the cc data and epoch
        # table are rewritten. Originals (npz + log) go to a timestamped copy in
        # ccfile_dir/dropped_epochs_backup/ before anything is changed.
        #
        pattern = ccfile_dir + source_name + band + "*.{0}.i*_cc.*.npz"
        full_files = sorted(glob.glob(pattern.format("full")))
        edit_files = sorted(glob.glob(pattern.format("edit")))
        for kind, flist in (("full", full_files), ("edit", edit_files)):
            if len(flist) > 1:
                print("Multiple {0} ccfiles for {1}, refusing to guess which to modify:\n".format(kind, source_name), flist)
                sys.exit(1)
        targets = full_files + edit_files
        if len(targets) == 0:
            print("No existing full or edit ccfiles for {0} in {1}; --drop_epochs only modifies existing files.".format(source_name, ccfile_dir))
            sys.exit(1)
        #
        # Load each file and work out which of its epochs match the request.
        #  A request may be an epoch name (YYYY_MM_DD) or a decimal epoch value.
        #
        def match_epochs(ep_info, req):
            names = np.array([str(n) for n in ep_info['epoch_name']])
            if req in names:
                return names == req
            try:
                val = float(req)
            except ValueError:
                return np.zeros(len(ep_info), dtype=bool)
            return np.isclose(ep_info['epoch_val'], val, rtol=0.0, atol=5e-4)
        #
        loaded = []
        found_anywhere = set()
        for npz_name in targets:
            with np.load(npz_name, allow_pickle=True) as z:
                contents = {k: z[k] for k in z.files}
            if ".full." in os.path.basename(npz_name):
                data_key, info_key = 'full_data', 'full_ep_info'
            else:
                data_key, info_key = 'ccdata', 'epoch_info'
            ep_info = contents[info_key]
            if 'core_pos' in contents and contents['core_pos'].shape != ep_info.shape:
                print("core_pos in {0} has shape {1} but {2} has {3} rows, so epochs cannot be dropped "
                      "from it safely. Nothing changed.".format(npz_name, contents['core_pos'].shape, info_key, len(ep_info)))
                sys.exit(1)
            drop_mask = np.zeros(len(ep_info), dtype=bool)
            missing = []
            for req in epochs_requested:
                m = match_epochs(ep_info, req)
                if m.any():
                    found_anywhere.add(req)
                    drop_mask |= m
                else:
                    missing.append(req)
            loaded.append((npz_name, contents, data_key, info_key, drop_mask, missing))
        #
        not_found = [req for req in epochs_requested if req not in found_anywhere]
        if not_found:
            print("Epoch(s) not found in any ccfile for {0}: {1}. Nothing changed.".format(source_name, not_found))
            print("Epochs available:", [str(n) for n in loaded[0][1][loaded[0][3]]['epoch_name']])
            sys.exit(1)
        #
        backup_dir = ccfile_dir + "dropped_epochs_backup/"
        os.makedirs(backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        #
        for npz_name, contents, data_key, info_key, drop_mask, missing in loaded:
            log_name = npz_name[:-len(".npz")] + ".log"
            base = os.path.basename(npz_name)[:-len(".npz")]
            ep_info = contents[info_key]
            ccdata = contents[data_key]
            dropped_names = [str(n) for n in ep_info['epoch_name'][drop_mask]]
            dropped_vals = ep_info['epoch_val'][drop_mask]
            #
            log_lines = ["----------------------------------------------",
                         "# {0}: create_cclist.py {1} --drop_epochs {2}".format(
                             time.strftime("%Y-%m-%d %H:%M:%S"), VERS, " ".join(epochs_requested))]
            if missing:
                log_lines.append("# Requested epoch(s) not present in this file (left as is): {0}".format(", ".join(missing)))
            if not drop_mask.any():
                log_lines.append("# No epochs dropped from {0}; file not modified.".format(os.path.basename(npz_name)))
                print("\n".join(log_lines))
                with open(log_name, 'a') as lf:
                    lf.write("\n".join(log_lines) + "\n")
                continue
            #
            # Back up the original npz and its log before changing anything
            #
            backup_npz = backup_dir + base + "." + stamp + ".npz"
            shutil.copy2(npz_name, backup_npz)
            backup_log = None
            if os.path.exists(log_name):
                backup_log = backup_dir + base + "." + stamp + ".log"
                shutil.copy2(log_name, backup_log)
            #
            # Drop the epochs: cc rows are keyed on the decimal epoch value
            #
            cc_drop = np.zeros(len(ccdata), dtype=bool)
            for v in dropped_vals:
                cc_drop |= np.isclose(ccdata['epoch'], v, rtol=0.0, atol=1e-6)
            contents[data_key] = ccdata[~cc_drop]
            contents[info_key] = ep_info[~drop_mask]
            n_left = len(contents[info_key])
            #
            # Edit files copied into a Results directory may carry core_pos: one (x, y) per
            #  epoch, matched to epoch_info by row only, so drop the same rows from it
            #  (its length was checked against epoch_info before any file was touched).
            #
            if 'core_pos' in contents:
                contents['core_pos'] = contents['core_pos'][~drop_mask]
            #
            # Write via a temporary file + rename so an interruption can't leave a half-written file
            #
            #  ('allow_pickle' is a stray array older numpy stored from the keyword; it is
            #   passed as the keyword here, as numpy >= 2 expects, and is read by nothing)
            tmp_stub = npz_name[:-len(".npz")] + ".tmp"
            contents.pop('allow_pickle', None)
            np.savez_compressed(tmp_stub, allow_pickle=True, **contents)
            os.replace(tmp_stub + ".npz", npz_name)
            #
            log_lines.append("# Dropped {0} epoch(s) from {1}: {2}".format(
                len(dropped_names), os.path.basename(npz_name),
                ", ".join("{0} ({1:.4f})".format(n, v) for n, v in zip(dropped_names, dropped_vals))))
            log_lines.append("# Removed {0} of {1} cc rows; {2} epochs remain.".format(cc_drop.sum(), len(ccdata), n_left))
            if 'core_pos' in contents:
                log_lines.append("# Dropped the same epoch(s) from core_pos; {0} core positions remain.".format(len(contents['core_pos'])))
            log_lines.append("# Original saved to: {0}".format(backup_npz))
            if backup_log is not None:
                log_lines.append("# Original log saved to: {0}".format(backup_log))
            if n_left < config['min_Nepoch']:
                log_lines.append("# WARNING: only {0} epochs remain, fewer than min_Nepoch={1}.".format(n_left, config['min_Nepoch']))
            print("\n".join(log_lines))
            with open(log_name, 'a') as lf:
                lf.write("\n".join(log_lines) + "\n")

    #
    if config['drop_epochs'] is not None:
        #
        # Drop epochs from existing full/edit ccfiles of a single source
        #
        import re
        if not re.match(r"^.{4}[+-].{3}$", source):
            print("--drop_epochs needs a single source name (e.g. 1226+023), not '{0}'.".format(source))
            sys.exit(1)
        if config['edit'] or config['re_edit']:
            print("--drop_epochs cannot be combined with --edit or --re_edit.")
            sys.exit(1)
        drop_epochs_from_source(source, config['drop_epochs'])
    elif config['edit'] or config['re_edit']:
        #
        # Edit existing ccfiles interactively
        #   
        curr_dir = os.getcwd()
        os.chdir(ccfile_dir)
        if source == "All":
            print("Looking for existing cc files to edit in directory: {0}".format(ccfile_dir))
            ccfiles_to_process = glob.glob("????[+-]???"+config['band']+"*.full.i*_cc.*.npz")
            exist_edit_files = glob.glob("????[+-]???"+config['band']+"*.edit.i*_cc.*.npz")
            #
            if config['re_edit']:
                ccfiles_to_process = exist_edit_files
            else:
                print("NOTE: If any edited cc files already exist, the script will skip those and only offer to edit the remaining full cc files.")
                if len(exist_edit_files) > 0:
                    print("The following edit files already exist and will be skipped:\n",exist_edit_files)
                    ccfiles_to_process = [f for f in ccfiles_to_process if f.replace(".full.",".edit.") not in exist_edit_files]
        else:
            if config['re_edit']:
                ccfiles_to_process = glob.glob(source + config['band'] + "*.edit.i*_cc.*.npz")
            else:
                ccfiles_to_process = glob.glob(source + config['band'] + "*.full.i*_cc.*.npz")
        ccfiles_to_process.sort()
        print("Found the following sources to process:\n",ccfiles_to_process)
        #
        edit_counter = 0
        for ccfile in ccfiles_to_process:
            #
            # Get the source name from the ccfile name
            #
            source_name = ccfile.split(config['band'])[0]
            # Handle hidden epochs and if requested
            epochs_to_hide = epochs_to_hide_for(source_name)
            # Actually edit the source
            print("Editing source: {0}".format(source_name))
            if edit_source(ccfile, source_name, epochs_to_hide=epochs_to_hide):
                edit_counter += 1
                if edit_counter % 20 == 0:
                    print("Edited {0} sources so far...".format(edit_counter))
                    print("Continue editing? (y/n)")
                    response = input().strip().lower()
                    if response not in ['y', 'yes']:
                        # Change back to the current directory
                        os.chdir(curr_dir)
                        break
        # Change back to the current directory
        os.chdir(curr_dir)
    else:
        #
        # If the "source" variable is a single source pattern, just process it.
        #
        import re
        single_source_pattern = r"^.{4}[+-].{3}$"
        #
        # Hidden epochs only matter for full files that will actually be built, so
        #  a protected source is asked about only then (existing files are skipped).
        def hide_for_build(source_name):
            if os.path.exists(full_cc_name(source_name) + ".npz"):
                return []
            return epochs_to_hide_for(source_name)
        #
        if re.match(single_source_pattern, source):
            process_source(source, hide_for_build(source))
            sys.exit(0)
        #
        # check if the source variable is instead a valid filename or just "All"
        #
        if source == "All":
            #
            # Get a list of all sources in the data directory for this band
            #
            curr_dir = os.getcwd()
            band_dir = root_data_dir + "data/"
            if band == 'k':
                band_dir = root_data_dir + "Kdata/"
            elif band == 'q':
                band_dir = root_data_dir + "Qdata/"
            os.chdir(band_dir)
            snames_to_process = glob.glob("????[+-]???")
            snames_to_process.sort()
            # Remove hidden sources if requested
            if config['check_hidden']:
                print("The following sources are listed as hidden in the MOJAVE database and will be skipped:\n",hidden_sources)
                snames_to_process = [s for s in snames_to_process if s not in hidden_sources]
            # Remove BK224 sources if requested
            if config['skip_bk224'] and band == 'u':
                print("The following BK224 sources will be skipped as requested:\n",bk224_sources)
                snames_to_process = [s for s in snames_to_process if s not in bk224_sources]
            if config['only_bk224'] and band == 'u':
                print("Processing only the following BK224 sources as requested:\n",bk224_sources)
                snames_to_process = [s for s in snames_to_process if s in bk224_sources]
            #
            print("Found the following sources to process:\n",snames_to_process)
            # Change back to the current directory
            os.chdir(curr_dir)
        #
        # Use source name as a filename to find sources to process
        #
        elif os.path.exists(source):
            with open(source, 'r') as f:
                snames_to_process = [line.strip() for line in f if line.strip()]
            print(f"Processing sources from {source} file:\n", snames_to_process)
        else:
            print(f"Sources file not found: {source}")
            exit(0)

        #
        # Run the processing in parallel
        #
        hide_map = {source_name: hide_for_build(source_name) for source_name in snames_to_process}
        Parallel(n_jobs=config['cpus'])(delayed(process_source)(source_name, hide_map[source_name]) for source_name in snames_to_process)


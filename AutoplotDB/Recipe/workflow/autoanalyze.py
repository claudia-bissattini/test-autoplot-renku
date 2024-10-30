import os
import shutil
import time
import pandas as pd
import glob
import traceback
import subprocess
from functools import partial
from multiprocessing import Pool, cpu_count
from .dynamic_recipe import recifier


def exclaim_print(word: str) -> None:
    """
    Print the given word surrounded by *** and new lines.
    
    This function is used to add *** and new lines to the given word. 
    It is primarily used to make the print message pop-up more when used in Jupyter notebook.
    
    Parameters:
        word (str): The word to be printed.
    
    Returns:
        None
    """
    print("\n ************************* \n")
    print(word)
    print("\n ************************* \n")


def lc_check(folder_path: str) -> None:
    """
    Check the time offset in the liquid chromatography file.

    This function takes the path of the data folder and checks the time offset in the liquid chromatography file.
    If the time offset is set incorrectly, it prints a warning message, prompting the user to fix it before re-running.

    Parameters:
        folder_path (str): The path of the data folder.

    Returns:
        None
    """
    try:
        lc_file_path = glob.glob(os.path.join(folder_path, "*LC.xlsx"))[0]
        df_lc = pd.read_excel(lc_file_path, sheet_name=1)
        if df_lc["Time offset"].isnull().any():
            os.remove(lc_file_path)
            exclaim_print("WARNING!! The time offset of the LC file is incorrect, the LC file will not be processed.")
        else:
            pass
    except:
        pass

def run_yadg_dgpost(d: str, show_error: bool = False, manual_recipe: bool = True) -> None:
    """
    Run yadg and dgpost on the given data folder.

    Parameters:
        d (str): Directory of the data folder to be processed by yadg/dgpost.
        show_error (bool): If True, the function will print the error message if an error occurs while running yadg/dgpost.
        manual_recipe (bool): If True, move the yadg and dgpost recipe files to the new directory structure.

    Returns:
        None
    """
    input_path = os.path.join("Recipe/data_for_dgbowl", d, "data")
    yadg_recipe_dir = os.path.join("Recipe/data_for_dgbowl", d, "recipe/yadg")
    dgpost_recipe_dir = os.path.join("Recipe/data_for_dgbowl", d, "recipe/dgpost")
    output_dir = os.path.join("Output", d)

    if not os.path.exists(output_dir):
        os.mkdir(output_dir)

    if not isinstance(manual_recipe, bool):
        raise ValueError("manual_recipe should be a boolean value. (True/False)")
    else:
        if not os.path.exists(yadg_recipe_dir):
                os.makedirs(yadg_recipe_dir)
        if not os.path.exists(dgpost_recipe_dir):
            os.makedirs(dgpost_recipe_dir)
    
    if manual_recipe:
        manual_yadg_recipes_dir = os.listdir("Recipe/yadg")[0]
        manual_dgpost_recipes_dir = os.listdir("Recipe/dgpost")
        shutil.copy(os.path.join("Recipe/yadg", manual_yadg_recipes_dir), yadg_recipe_dir)
        for recipe in manual_dgpost_recipes_dir:
            shutil.copy(os.path.join("Recipe/dgpost", recipe), dgpost_recipe_dir)

    else:
        recifier.generate_recipe(yadg_recipe_dir, dgpost_recipe_dir, input_path)

    recipe_output_dir = os.path.join(output_dir, "recipe_for_dgbowl")
    if not os.path.exists(recipe_output_dir):
        shutil.copytree(os.path.join("Recipe/data_for_dgbowl", d, "recipe"), recipe_output_dir)

    yadg_recipe = os.listdir(yadg_recipe_dir)[0]
    dgpost_recipes = os.listdir(dgpost_recipe_dir)
    dgpost_recipes.sort()

    command_yadg = f"yadg preset -p {yadg_recipe_dir}/{{}} {{}} {output_dir}/datagram_{{}}.nc --ignore-merge-errors"
    command_dgpost = f"dgpost {{}} --patch {output_dir}/datagram_{{}} -v"
    

    ls_files_to_transfer = []
    try:
        metadata_files_dir = glob.glob(os.path.join(input_path, "*-metadata.xlsx"))
        shutil.move(metadata_files_dir[0], output_dir)
    except:
        raise FileNotFoundError("Metadata file not found in the data folder.")

    flow_file_dir = glob.glob(os.path.join(input_path, "*flow_for_yadg.csv"))
    ls_files_to_transfer.append(flow_file_dir[0])

    try:
        pressure_file_dir = glob.glob(os.path.join(input_path, "*pressure_for_yadg.csv"))
        ls_files_to_transfer.append(pressure_file_dir[0])
    except:
        pass

    try:
        temperature_file_dir = glob.glob(os.path.join(input_path, "*temperature_for_yadg.csv"))
        ls_files_to_transfer.append(temperature_file_dir[0])
    except:
        pass

    for file in ls_files_to_transfer:
        shutil.copy(file, output_dir)

    full_command_yadg = command_yadg.format(yadg_recipe, input_path, d, d)

    lc_check(input_path)
    exclaim_print(f"Start yadg on: {d}")

    if show_error:
        try:
            subprocess.run(full_command_yadg, shell=True, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as e:
            print(f"Error occurred while running yadg command for {d}:\n{e.output}")
            traceback.print_exc()

        exclaim_print(f"Start dgpost on: {d}")

        for recipe in dgpost_recipes:
            try:
                full_command_dgpost = command_dgpost.format(os.path.join(dgpost_recipe_dir, recipe), d, d)
                subprocess.run(full_command_dgpost, shell=True, check=True, capture_output=True, text=True)
            except subprocess.CalledProcessError as e:
                print(f"Error occurred while running dgpost command for {d} with recipe {recipe}:\n{e.output}")
                traceback.print_exc()
    else:
        try:
            subprocess.run(full_command_yadg, shell=True, check=True, capture_output=True, text=True)
        except:
            pass

        exclaim_print(f"Start dgpost on: {d}")
        for recipe in dgpost_recipes:
            try:
                full_command_dgpost = command_dgpost.format(os.path.join(dgpost_recipe_dir, recipe), d, d)
                subprocess.run(full_command_dgpost, shell=True, check=True, capture_output=True, text=True)
            except:
                pass

    try:
        shutil.rmtree(os.path.join("Recipe/data_for_dgbowl", d))
    except:
        time.sleep(2)
        shutil.rmtree(os.path.join("Recipe/data_for_dgbowl", d))



def auto_dgbowl(multi_processing: bool =True, show_error: bool =False, **kwargs):
    """
    Run yadg and dgpost on all the data folders in the data_for_dgbowl directory.
    
    This function runs yadg and dgpost on all the data folders in the data_for_dgbowl directory.
    
    Parameters: multi_processing(bool): If True, the function will use multiprocessing to run yadg/dgpost on all the data folders. 
                                        If flag is False, the function will run yadg/dgpost on all the data folders using a single CPU core.
                show_error(bool): If True, the function will print the error message if an error occurs while running yadg/dgpost.
                **kwargs: Additional keyword arguments to be passed to the run_yadg_dgpost function.
                    - manual_recipe(bool): If True, the function will use the recipe provided in the Recipe/yadg and Recipe/dgpost directories.
                    If False, the fucntion will dynamically genererated yadg/recipe based on the avilability of the files in the data folder.
                
    Returns: None   
    """
    dirs = [d for d in os.listdir("Recipe/data_for_dgbowl") if os.path.isdir(os.path.join("Recipe/data_for_dgbowl", d))]
    if multi_processing:
        num_processes = min(cpu_count(), len(dirs))
        print("Start processing yadg/dgpost (Multiprocessing)")

        # Create a new version of the function with `show_error` set.
        func = partial(run_yadg_dgpost, show_error=show_error, **kwargs)

        with Pool(processes=num_processes) as pool:
            pool.map(func, dirs)
    else:
        print("Start processing yadg/dgpost (Using single CPU core)")
        for d in dirs:
            run_yadg_dgpost(d, show_error=show_error, **kwargs)

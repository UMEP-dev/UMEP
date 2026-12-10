
import sys
import subprocess
import os
from pathlib import Path
import platform
from packaging import version
import numpy as np
from qgis.core import Qgis, QgsMessageLog


# locate QGIS-python interpreter
def locate_py():

    # get Python version
    str_ver_qgis = sys.version.split(" ")[0]

    try:
        # non-Linux
        path_py = os.environ["PYTHONHOME"]
    except KeyError:
        # Linux
        path_py = sys.executable

    # convert to Path for easier processing
    path_py = Path(path_py)

    # pre-defined paths for python executable
    if platform.system() == "Windows":
        candidates = [
            path_py
            / (
                "../../bin/pythonw.exe"
                if version.parse(str_ver_qgis) >= version.parse("3.9.1")
                else "pythonw.exe"
            ),
            path_py.with_name("pythonw.exe"),
        ]
    else:
        candidates = [
            path_py / "bin" / "python3",
            path_py / "bin" / "python",
            path_py.with_name("python3"),
            path_py.with_name("python"),
        ]

    for candidate_path in candidates:
        if candidate_path.is_file():
            return candidate_path.resolve(strict=True)

    raise RuntimeError(
        "UMEP cannot locate the Python interpreter used by QGIS!"
    )


# check if supy is installed
def check_supy_version():
    try:
        path_pybin = locate_py()

        list_cmd = [
            str(path_pybin),
            "-m",
            "pip",
            "show",
            "supy",
        ]

        # B603 reviewed: fixed package name and arguments,
        # trusted QGIS Python interpreter, no shell execution.
        list_info = subprocess.check_output(  # nosec B603
            list_cmd,
            shell=False,
            encoding="UTF8",
        ).split("\n")

        str_ver = list_info[1].split(":")[1].strip()
        return str_ver

    except Exception as e:
        raise RuntimeError(
            "UMEP cannot identify a supy installation!"
        ) from e


# install supy
def install_umep_python(ver=None):
    str_ver = f"=={version.Version(str(ver))}" if ver else ""

    # get Python version
    str_ver_qgis = sys.version.split(" ")[0]

    try:
        path_pybin = locate_py()

        # update pip to use new features
        list_cmd0 = [
            str(path_pybin),
            "-m",
            "pip",
            "install",
            "pip",
            "-U",
            "--user",
        ]

        # B603 reviewed: fixed pip upgrade command,
        # trusted QGIS Python interpreter, no shell execution.
        str_info0 = subprocess.check_output(  # nosec B603
            list_cmd0,
            shell=False,
            stderr=subprocess.STDOUT,
            encoding="UTF8",
        )

        # install supy and dependencies
        str_use_feature = (
            "--use-feature=2020-resolver"
            if version.parse(str_ver_qgis) <= version.parse("3.9.1")
            else ""
        )

        # Select correct supy version via extras (numpy 1 vs 2)
        numpy_major = np.__version__.split(".")[0]

        if numpy_major not in ("1", "2"):
            raise RuntimeError(
                f"Unsupported NumPy version: {np.__version__}"
            )

        numpy_extra = f"[numpy{numpy_major}]"

        list_cmd = [
            str(path_pybin),
            "-m",
            "pip",
            "install",
            f"umep-reqs{numpy_extra}{str_ver}",
            "-U",
            "--user",
            "--prefer-binary",
        ]

        if str_use_feature:
            list_cmd.append(str_use_feature)

        # B603 reviewed: fixed package name, validated version,
        # restricted NumPy extras, no shell execution.
        str_info = subprocess.check_output(  # nosec B603
            list_cmd,
            shell=False,
            stderr=subprocess.STDOUT,
            encoding="UTF8",
        )

        str_info = str_info.split("\n")[-2].strip()

        str_info = (
            str_info
            if "Successfully installed UMEP dependent Python packages"
            in str_info
            else "UMEP dependent Python packages has already been installed!"
        )

        return str_info

    except subprocess.CalledProcessError as exc:
        QgsMessageLog.logMessage(
            f"Error running {exc.cmd}:\n{exc.stdout}",
            level=Qgis.MessageLevel.Warning,
        )
        raise


# uninstall supy
def uninstall_umep_python():

    try:
        path_pybin = locate_py()

        list_cmd = [
            str(path_pybin),
            "-m",
            "pip",
            "uninstall",
            "umep-reqs",
            "-y",
        ]

        # B603 reviewed: fixed package name and arguments,
        # trusted QGIS Python interpreter, no shell execution.
        list_info = subprocess.check_output(  # nosec B603
            list_cmd,
            shell=False,
            encoding="UTF8",
        ).split("\n")

        str_info = list_info[-2].strip()
        return str_info

    except Exception as e:
        raise RuntimeError(
            "UMEP couldn't uninstall umep-reqs!"
        ) from e


# set up umep
def setup_umep_python(ver=None, debug=False):
    if debug:
        uninstall_umep_python()
        install_umep_python(ver)

    try:
        # check if supy and others have been installed
        import supy as sp

        sp.show_version()

    except Exception:
        # install supy
        install_umep_python(ver)


# import sys
# import subprocess
# import os
# from pathlib import Path
# import platform
# from packaging import version
# import numpy as np
# from qgis.core import Qgis, QgsMessageLog


# # locate QGIS-python interpreter
# def locate_py():

#     # get Python version
#     str_ver_qgis = sys.version.split(" ")[0]

#     try:
#         # non-Linux
#         path_py = os.environ["PYTHONHOME"]
#     except Exception:
#         # Linux
#         path_py = sys.executable

#     # convert to Path for eaiser processing
#     path_py = Path(path_py)

#     # pre-defined paths for python executable
#     if platform.system() == "Windows":
#         candidates = [
#             path_py
#             / (
#                 "../../bin/pythonw.exe"
#                 if version.parse(str_ver_qgis) >= version.parse("3.9.1")
#                 else "pythonw.exe"
#             ),
#             path_py.with_name("pythonw.exe"),
#         ]
#     else:
#         candidates = [
#             path_py / "bin" / "python3",
#             path_py / "bin" / "python",
#             path_py.with_name("python3"),
#             path_py.with_name("python"),
#         ]

#     for candidate_path in candidates:
#         if candidate_path.exists():
#             return candidate_path

#     raise RuntimeError(
#         "UMEP cannot locate the Python interpreter used by QGIS!"
#     )


# # check if supy is installed
# def check_supy_version():
#     try:
#         path_pybin = locate_py()
#         list_cmd = f"{str(path_pybin)} -m pip show supy".split()
#         list_info = subprocess.check_output(list_cmd, encoding="UTF8").split(
#             "\n"
#         )
#         str_ver = list_info[1].split(":")[1].strip()
#         return str_ver
#     except Exception:
#         raise RuntimeError(
#             "UMEP cannot identify a supy installation!"
#         ) from Exception


# # install supy
# def install_umep_python(ver=None):
#     str_ver = f"=={ver}" if ver else ""
#     # get Python version
#     str_ver_qgis = sys.version.split(" ")[0]

#     try:
#         path_pybin = locate_py()
#         # update pip to use new features
#         list_cmd0 = f"{str(path_pybin)} -m pip install pip -U --user".split()
#         str_info0 = subprocess.check_output(
#             list_cmd0, stderr=subprocess.STDOUT, encoding="UTF8"
#         )

#         # install supy and dependencies
#         str_use_feature = (
#             "--use-feature=2020-resolver"
#             if version.parse(str_ver_qgis) <= version.parse("3.9.1")
#             else ""
#         )
#         # Select correct supy version via extras (numpy 1 vs 2)
#         numpy_major = np.__version__.split(".")[0]
#         numpy_extra = f"[numpy{numpy_major}]"
#         list_cmd = f"{str(path_pybin)} -m pip install umep-reqs{numpy_extra}{str_ver} -U --user --prefer-binary {str_use_feature}".split()

#         str_info = subprocess.check_output(
#             list_cmd, stderr=subprocess.STDOUT, encoding="UTF8"
#         )

#         str_info = str_info.split("\n")[-2].strip()

#         str_info = (
#             str_info
#             if "Successfully installed UMEP dependent Python packages"
#             in str_info
#             else f"UMEP dependent Python packages has already been installed!"
#         )
#         return str_info
#     except subprocess.CalledProcessError as exc:
#         QgsMessageLog.logMessage(
#             f"Error running {exc.args}:\n{exc.stdout}",
#             level=Qgis.MessageLevel.Warning,
#         )
#         raise


# # uninstall supy
# def uninstall_umep_python():

#     try:
#         path_pybin = locate_py()
#         list_cmd = f"{str(path_pybin)} -m pip uninstall umep-reqs -y".split()
#         list_info = subprocess.check_output(list_cmd, encoding="UTF8").split(
#             "\n"
#         )

#         str_info = list_info[-2].strip()
#         return str_info
#     except Exception:
#         raise RuntimeError(
#             f"UMEP couldn't uninstall umep-reqs!"
#         ) from Exception


# # set up umep
# def setup_umep_python(ver=None, debug=False):
#     if debug:
#         uninstall_umep_python()
#         install_umep_python(ver)

#     try:
#         # check if supy and others have been installed
#         import supy as sp

#         sp.show_version()

#     except Exception:
#         # install supy
#         install_umep_python(ver)



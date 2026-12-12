#!/bin/bash
# Inside the Colima container `paircars` (as root): a separate env `paircars_nb` for the walkthrough
# notebook, with the P-AIRCARS commit calculon runs (fd52fd4ce, calculon-upstream branch, cloned to
# /data/walkthrough/P-AIRCARS-fd52), JupyterLab and the Mac fixes. The env `paircars` is not touched.
# Started by walkthrough/mac/setup_nb.sh.
set -euo pipefail
source /opt/miniforge3/etc/profile.d/conda.sh
# User paircars has an older P-AIRCARS 3.0.7 in ~/.local (the Mac pipeline setup, 2 Oct 2026). Python
# puts ~/.local before the env, so the kernel must ignore it (PYTHONNOUSERSITE, also in the kernelspec).
export PYTHONNOUSERSITE=1
unset PYTHONPATH || true
if [[ ! -d /opt/miniforge3/envs/paircars_nb ]]; then
  conda create -y -q --clone paircars -n paircars_nb
fi
conda activate paircars_nb
SITE=/opt/miniforge3/envs/paircars_nb/lib/python3.10/site-packages
pip install -q --no-deps --force-reinstall /data/walkthrough/P-AIRCARS-fd52
pip install -q "/data/walkthrough/P-AIRCARS-fd52"            # any dependency the newer commit added
pip install -q jupyterlab "ipykernel<6.30" "jupyter_client<8.7" nbclient
PAIRCARS_SITE=$SITE python /tmp/macos_fixes.py patch-code
mkdir -p $SITE/prefect/server/ui_build && chmod 777 $SITE/prefect/server/ui_build
chmod -R a+rX /opt/miniforge3/envs/paircars_nb
su -s /bin/bash paircars -c "source /opt/miniforge3/etc/profile.d/conda.sh && conda activate paircars_nb && \
  python -m ipykernel install --user --name paircars_nb --display-name 'P-AIRCARS walkthrough (paircars_nb)' \
    --env PYTHONNOUSERSITE 1 && PYTHONNOUSERSITE=1 python -c 'import paircars; print(\"kernel paircars:\", paircars.__file__)'"
python -c "import casatasks, paircars, jupyterlab; from paircars.utils.selfcal_utils import calc_leakage; print('paircars', paircars.__file__)"
git -C /data/walkthrough/P-AIRCARS-fd52 log --oneline -1
echo NB_ENV_OK

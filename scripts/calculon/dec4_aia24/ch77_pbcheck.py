"""Undo P-AIRCARS primary-beam correction (its own get_pbcor_image, restore=True) for 97.28 and
98.56 MHz at 03:52:26.5 UT and compare: is the 98.56 MHz excess in the apparent (uncorrected) map?"""
import os, numpy as np
from astropy.io import fits
from paircars.pipeline.single_image_mwapbcor import get_pbcor_image
I="/scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_rfiflag/20151204/1133236216_target/imagedir_f_1.28_t_10.0_pol_IQUV_w_briggs_0.0_iquv/pbcor_images"
mf="/scratch/andre_csillaghy/paircars/data/1133236216_ch76-77/1133236216.metafits"
tmp="/scratch/andre_csillaghy/paircars/ch77_pbcheck"; os.makedirs(tmp, exist_ok=True)
res={}
for f in ("97.28","98.56"):
    src=f"{I}/time_20151204035226.5_freq_{f}_pol_IQUV_pbcor.fits"
    out=get_pbcor_image(src, f"{tmp}/app_{f}", mf, restore=True, nthreads=4)
    out = out if out and os.path.exists(out) else [os.path.join(tmp,x) for x in os.listdir(tmp) if f in x][0]
    a=np.squeeze(fits.getdata(src))[0]; b=np.squeeze(fits.getdata(out))[0]
    j=np.unravel_index(np.nanargmax(a),a.shape)
    res[f]=(np.nanmax(a), np.nanmax(b), b[j]/a[j])
    print(f, "pbcor peak %.1f  apparent peak %.1f  beam gain at peak %.4f" % res[f], out)
print("ratio 98.56/97.28: pbcor %.3f  apparent %.3f  beam %.3f" % tuple(res["98.56"][i]/res["97.28"][i] for i in range(3)))

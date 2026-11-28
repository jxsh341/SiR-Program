"""A1 intact read-back probe -- CALIBRATION seeds only. Diagnostic."""
import sys
sys.path.insert(0, '.')
from src.m1.stage3_matrix_v51 import load_frozen_readback
from src.m1.v51_parameters import FROZEN_CHECKPOINT
from src.m1.v51_als import V51ALSWorkingMemory, RidgeCellDecoder
from src.m1.v51_task import V51TaskEnv

rb = load_frozen_readback('results/m1_stage3_v51/gates.json')
dec = RidgeCellDecoder.from_dict(rb['decoder'])
for seed in (900, 901, 902, 903):
    env = V51TaskEnv(seed=seed, reveal_resource_location=False, r_sense=1,
                     recovery_step_budget=40)
    truth = tuple(env.resource_pos)
    wm = V51ALSWorkingMemory(seed=42, configuration='CFG-TRAINED',
                              checkpoint=FROZEN_CHECKPOINT['path'],
                              require_checkpoint_sha256=FROZEN_CHECKPOINT['sha256'],
                              cue_codebook=rb.get('cue_prototypes'),
                              cue_cells=rb.get('cue_cells'))
    from src.m1.v51_als import cue_row_for_cell
    row = cue_row_for_cell(truth, rb['cue_prototypes'], rb['cue_cells'])
    wm.present_cue(truth, row)
    for _ in range(int(rb['delay'])):
        wm.blank_step()
    got = dec.predict(wm.state_vector())
    print(f"   seed {seed}: truth={list(truth)}  intact_decodes_to={got.get('value')}  "
          f"margin={got.get('margin'):.4f}  CORRECT={list(got.get('value') or []) == list(truth)}")

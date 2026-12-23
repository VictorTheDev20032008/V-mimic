#!/usr/bin/env bash
lerobot-train \
  --dataset.repo_id=vmimic/s_p_x_p_b_ng_v_o_khay_tr_i_2_tay_shadow_48_dof \
  --dataset.root=./lerobot_v21 \
  --policy.type=act \
  --output_dir=./outputs/act_s_p_x_p_b_ng_v_o_khay_tr_i_2_tay_shadow_48_dof \
  --steps=20000 --batch_size=16

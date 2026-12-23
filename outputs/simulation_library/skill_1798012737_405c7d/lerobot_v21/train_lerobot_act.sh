#!/usr/bin/env bash
lerobot-train \
  --dataset.repo_id=vmimic/sap_xep_bong_do_vao_khay_trai_2_tay_shadow \
  --dataset.root=./lerobot_v21 \
  --policy.type=act \
  --output_dir=./outputs/act_sap_xep_bong_do_vao_khay_trai_2_tay_shadow \
  --steps=20000 --batch_size=16

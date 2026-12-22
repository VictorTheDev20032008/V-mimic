window.VMIMIC_DATA = {
  "manifest": {
    "task": "Lift",
    "robots": [
      "Panda",
      "UR5e"
    ],
    "think_aloud_transcript": {
      "provider": "VNPT SmartVoice STT (Simulated Ready)",
      "language": "vi-VN",
      "full_text_vi": "Tiếp cận từ phía trên khối linh kiện, căn tâm kẹp chính xác, đóng ngàm giữ ổn định và nâng thẳng lên vị trí kiểm tra chất lượng.",
      "segments": [
        {
          "start_sec": 0.0,
          "end_sec": 2.5,
          "text_vi": "Tiếp cận và căn chỉnh tâm phía trên vật thể.",
          "tacit_cue": "normal"
        },
        {
          "start_sec": 2.5,
          "end_sec": 4.8,
          "text_vi": "Đóng ngàm kẹp nhẹ vừa đủ lực, giữ ổn định vật thể.",
          "tacit_cue": "gentle_force"
        },
        {
          "start_sec": 4.8,
          "end_sec": 8.0,
          "text_vi": "Di chuyển chậm, căn đúng vị trí đích và hoàn tất thao tác.",
          "tacit_cue": "slow_precision"
        }
      ]
    },
    "subtask_segmentation": {
      "provider": "VNPT v-swift (Validated Schema Ready)",
      "task_name": "Lift",
      "domain_tags": [
        "manufacturing_kitting",
        "retail_fulfillment"
      ],
      "subtasks": [
        {
          "step_id": 1,
          "skill_name": "reach",
          "start_ratio": 0.0,
          "end_ratio": 0.35,
          "instruction_vi": "Tiếp cận thẳng phía trên khối linh kiện",
          "instruction_en": "Reach directly above target component",
          "compliance_force_limit_n": 25.0,
          "verified_by_human": false
        },
        {
          "step_id": 2,
          "skill_name": "grasp",
          "start_ratio": 0.35,
          "end_ratio": 0.65,
          "instruction_vi": "Hạ ngàm kẹp, căn tâm và đóng kẹp chắc chắn",
          "instruction_en": "Descend, center, and securely grasp component",
          "compliance_force_limit_n": 15.0,
          "verified_by_human": false
        },
        {
          "step_id": 3,
          "skill_name": "lift",
          "start_ratio": 0.65,
          "end_ratio": 1.0,
          "instruction_vi": "Nâng thẳng khối linh kiện lên cao độ kiểm tra chất lượng",
          "instruction_en": "Lift component smoothly to inspection height",
          "compliance_force_limit_n": 15.0,
          "verified_by_human": false
        }
      ]
    },
    "qa_report": {
      "provider": "VNPT v-flash (QA Generator Ready)",
      "dataset_name": "v_mimic_lift",
      "total_generated": 10,
      "passed_physics_gate": 8,
      "rejected_physics_gate": 2,
      "physical_validity_rate_pct": 80.0,
      "estimated_teleop_cost_saved_usd": 20.0,
      "sovereign_compliance_badge": "SOVEREIGN VNPT CLOUD · NĐ 13/2023 VERIFIED",
      "executive_summary_vi": "Bộ dữ liệu 'v_mimic_lift' đã nhân bản thành công 8/10 quỹ đạo vượt qua MuJoCo Physics Verification Gate (tỷ lệ hợp lệ vật lý 80.0%). Toàn bộ 2 mẫu có nguy cơ va chạm/trượt đã bị cách ly tự động trước khi xuất chuẩn Hugging Face LeRobotDataset v2.1. Ước tính tiết kiệm ~$20.0 chi phí teleoperation so với thu thập truyền thống, đồng thời đảm bảo 100% chủ quyền dữ liệu tại Việt Nam."
    },
    "failure_diagnoses": [
      {
        "provider": "VNPT v-swift (Failure Reasoner Ready)",
        "episode_id": 3,
        "failure_category": "grasp_slip",
        "root_cause_vi": "Vật thể bị trượt khỏi ngàm kẹp do tọa độ đóng kẹp lệch tâm hoặc nhiễu ma sát cao.",
        "recommended_fix_vi": "Giảm tốc độ tiếp cận giai đoạn Grasp xuống 65% và tăng thời gian giữ ổn định thêm 4 bước.",
        "suggested_param_patch": {
          "approach_speed_scale": 0.65,
          "grasp_dwell_steps": 10
        }
      },
      {
        "provider": "VNPT v-swift (Failure Reasoner Ready)",
        "episode_id": 9,
        "failure_category": "grasp_slip",
        "root_cause_vi": "Vật thể bị trượt khỏi ngàm kẹp do tọa độ đóng kẹp lệch tâm hoặc nhiễu ma sát cao.",
        "recommended_fix_vi": "Giảm tốc độ tiếp cận giai đoạn Grasp xuống 65% và tăng thời gian giữ ổn định thêm 4 bước.",
        "suggested_param_patch": {
          "approach_speed_scale": 0.65,
          "grasp_dwell_steps": 10
        }
      }
    ],
    "episodes": [
      {
        "episode_id": 0,
        "robot": "Panda",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 111,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 7.82,
        "peak_contact_force_n": 10.05,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0000_Panda.npz",
        "video_file": "videos/ep_0000_Panda_pass.mp4"
      },
      {
        "episode_id": 1,
        "robot": "Panda",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 101,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 8.0,
        "peak_contact_force_n": 10.87,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0001_Panda.npz",
        "video_file": "videos/ep_0001_Panda_pass.mp4"
      },
      {
        "episode_id": 2,
        "robot": "Panda",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 102,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 7.58,
        "peak_contact_force_n": 9.93,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0002_Panda.npz",
        "video_file": "videos/ep_0002_Panda_pass.mp4"
      },
      {
        "episode_id": 3,
        "robot": "Panda",
        "task": "Lift",
        "status": "REJECT",
        "reject_reason": "grasp_slip",
        "stress_test_case": true,
        "n_steps": 92,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 7.5,
        "peak_contact_force_n": 0.9,
        "final_reward": 0.004,
        "npz_file": "",
        "video_file": "videos/ep_0003_Panda_reject.mp4"
      },
      {
        "episode_id": 4,
        "robot": "Panda",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 105,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 8.04,
        "peak_contact_force_n": 11.12,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0004_Panda.npz",
        "video_file": ""
      },
      {
        "episode_id": 5,
        "robot": "UR5e",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 106,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 8.07,
        "peak_contact_force_n": 34.12,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0005_UR5e.npz",
        "video_file": "videos/ep_0005_UR5e_pass.mp4"
      },
      {
        "episode_id": 6,
        "robot": "UR5e",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 113,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 8.2,
        "peak_contact_force_n": 28.82,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0006_UR5e.npz",
        "video_file": "videos/ep_0006_UR5e_pass.mp4"
      },
      {
        "episode_id": 7,
        "robot": "UR5e",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 109,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 8.08,
        "peak_contact_force_n": 11.61,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0007_UR5e.npz",
        "video_file": "videos/ep_0007_UR5e_pass.mp4"
      },
      {
        "episode_id": 8,
        "robot": "UR5e",
        "task": "Lift",
        "status": "PASS",
        "reject_reason": null,
        "stress_test_case": false,
        "n_steps": 107,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 8.12,
        "peak_contact_force_n": 23.55,
        "final_reward": 1.0,
        "npz_file": "episodes/ep_0008_UR5e.npz",
        "video_file": ""
      },
      {
        "episode_id": 9,
        "robot": "UR5e",
        "task": "Lift",
        "status": "REJECT",
        "reject_reason": "grasp_slip",
        "stress_test_case": true,
        "n_steps": 107,
        "stage_reached": 4,
        "total_stages": 4,
        "mean_tracking_error_mm": 7.48,
        "peak_contact_force_n": 0.88,
        "final_reward": 0.004,
        "npz_file": "",
        "video_file": "videos/ep_0009_UR5e_reject.mp4"
      }
    ]
  },
  "benchmark": {
    "pickplace_can": {
      "total": 5,
      "passed": 5,
      "pass_rate_pct": 100.0,
      "mean_tracking_error_mm": 8.78,
      "episodes": [
        {
          "episode_id": 0,
          "robot": "Panda",
          "task": "PickPlaceCan",
          "status": "PASS",
          "n_steps": 221,
          "mean_tracking_error_mm": 10.13,
          "peak_contact_force_n": 20.18,
          "video_file": "videos/pickplace_can_ep0_pass.mp4"
        },
        {
          "episode_id": 1,
          "robot": "Panda",
          "task": "PickPlaceCan",
          "status": "PASS",
          "n_steps": 215,
          "mean_tracking_error_mm": 8.62,
          "peak_contact_force_n": 20.09,
          "video_file": ""
        },
        {
          "episode_id": 2,
          "robot": "Panda",
          "task": "PickPlaceCan",
          "status": "PASS",
          "n_steps": 218,
          "mean_tracking_error_mm": 9.06,
          "peak_contact_force_n": 20.46,
          "video_file": ""
        },
        {
          "episode_id": 3,
          "robot": "Panda",
          "task": "PickPlaceCan",
          "status": "PASS",
          "n_steps": 210,
          "mean_tracking_error_mm": 7.88,
          "peak_contact_force_n": 20.05,
          "video_file": ""
        },
        {
          "episode_id": 4,
          "robot": "Panda",
          "task": "PickPlaceCan",
          "status": "PASS",
          "n_steps": 214,
          "mean_tracking_error_mm": 8.19,
          "peak_contact_force_n": 20.18,
          "video_file": ""
        }
      ]
    },
    "cross_embodiment_lift": {
      "total_generated": 10,
      "passed": 8,
      "rejected": 2,
      "validity_rate_pct": 80.0,
      "robots": [
        "Panda",
        "UR5e"
      ]
    },
    "ablation_closed_loop": {
      "protocol": "Common Random Numbers (12 Unseen MuJoCo Lift layouts, MLP 128x128 Imitation Policy)",
      "baseline_raw_2_demos": {
        "n_unseen_trials": 12,
        "success_count": 0,
        "unseen_success_rate_pct": 0.0,
        "mean_stage_q_score": 4.2,
        "mean_closest_approach_mm": 99.3
      },
      "no_physics_gate_25_demos": {
        "n_unseen_trials": 12,
        "success_count": 5,
        "unseen_success_rate_pct": 41.7,
        "mean_stage_q_score": 50.0,
        "mean_closest_approach_mm": 50.6
      },
      "vmimic_full_25_demos_physics_gate": {
        "n_unseen_trials": 12,
        "success_count": 11,
        "unseen_success_rate_pct": 91.7,
        "mean_stage_q_score": 95.8,
        "mean_closest_approach_mm": 10.4
      },
      "policy_rollout_video": "videos/vmimic_policy_unseen_pass.mp4"
    },
    "ood_robustness_t0_t3": {
      "T0_nominal_unseen": {
        "trials": 10,
        "successes": 8,
        "success_rate_pct": 80.0,
        "q_score_pct": 87.5
      },
      "T1_friction_minus25pct": {
        "trials": 10,
        "successes": 7,
        "success_rate_pct": 70.0,
        "q_score_pct": 77.5
      },
      "T2_sensor_noise_3mm": {
        "trials": 10,
        "successes": 10,
        "success_rate_pct": 100.0,
        "q_score_pct": 100.0
      },
      "T3_combined_stress": {
        "trials": 10,
        "successes": 8,
        "success_rate_pct": 80.0,
        "q_score_pct": 90.0
      }
    }
  },
  "lerobot_info": {
    "codebase_version": "v2.1",
    "robot_type": "Panda",
    "total_episodes": 4,
    "total_frames": 419,
    "total_tasks": 1,
    "total_videos": 4,
    "total_chunks": 1,
    "chunks_size": 1000,
    "fps": 20,
    "splits": {
      "train": "0:4"
    },
    "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
    "video_path": "videos/chunk-{episode_chunk:03d}/{video_key}/episode_{episode_index:06d}.mp4",
    "features": {
      "observation.state": {
        "dtype": "float32",
        "shape": [
          9
        ]
      },
      "action": {
        "dtype": "float32",
        "shape": [
          7
        ]
      },
      "observation.images.front": {
        "dtype": "video",
        "shape": [
          256,
          256,
          3
        ]
      },
      "timestamp": {
        "dtype": "float32",
        "shape": [
          1
        ]
      },
      "frame_index": {
        "dtype": "int64",
        "shape": [
          1
        ]
      },
      "episode_index": {
        "dtype": "int64",
        "shape": [
          1
        ]
      },
      "index": {
        "dtype": "int64",
        "shape": [
          1
        ]
      },
      "task_index": {
        "dtype": "int64",
        "shape": [
          1
        ]
      }
    },
    "sovereign_metadata": {
      "platform": "V-Mimic Studio (VNPT AI Hackathon 2026)",
      "decree_13_compliant": true,
      "qa_report": {
        "provider": "VNPT v-flash (QA Generator Ready)",
        "dataset_name": "v_mimic_lift",
        "total_generated": 10,
        "passed_physics_gate": 8,
        "rejected_physics_gate": 2,
        "physical_validity_rate_pct": 80.0,
        "estimated_teleop_cost_saved_usd": 20.0,
        "sovereign_compliance_badge": "SOVEREIGN VNPT CLOUD · NĐ 13/2023 VERIFIED",
        "executive_summary_vi": "Bộ dữ liệu 'v_mimic_lift' đã nhân bản thành công 8/10 quỹ đạo vượt qua MuJoCo Physics Verification Gate (tỷ lệ hợp lệ vật lý 80.0%). Toàn bộ 2 mẫu có nguy cơ va chạm/trượt đã bị cách ly tự động trước khi xuất chuẩn Hugging Face LeRobotDataset v2.1. Ước tính tiết kiệm ~$20.0 chi phí teleoperation so với thu thập truyền thống, đồng thời đảm bảo 100% chủ quyền dữ liệu tại Việt Nam."
      },
      "subtasks": [
        {
          "step_id": 1,
          "skill_name": "reach",
          "start_ratio": 0.0,
          "end_ratio": 0.35,
          "instruction_vi": "Tiếp cận thẳng phía trên khối linh kiện",
          "instruction_en": "Reach directly above target component",
          "compliance_force_limit_n": 25.0,
          "verified_by_human": false
        },
        {
          "step_id": 2,
          "skill_name": "grasp",
          "start_ratio": 0.35,
          "end_ratio": 0.65,
          "instruction_vi": "Hạ ngàm kẹp, căn tâm và đóng kẹp chắc chắn",
          "instruction_en": "Descend, center, and securely grasp component",
          "compliance_force_limit_n": 15.0,
          "verified_by_human": false
        },
        {
          "step_id": 3,
          "skill_name": "lift",
          "start_ratio": 0.65,
          "end_ratio": 1.0,
          "instruction_vi": "Nâng thẳng khối linh kiện lên cao độ kiểm tra chất lượng",
          "instruction_en": "Lift component smoothly to inspection height",
          "compliance_force_limit_n": 15.0,
          "verified_by_human": false
        }
      ]
    }
  },
  "videos": [
    {
      "src": "assets/human_to_robot_splitscreen.mp4",
      "title": "1. Chia đôi màn hình: Tay người (21 khớp · NĐ 13) -> Robot Panda",
      "status": "PASS",
      "caption": "Bằng chứng trực quan chuyển động bàn tay người (MediaPipe + Auto-Blur NĐ 13) điều khiển trực tiếp cánh tay Franka Panda trong MuJoCo."
    },
    {
      "src": "assets/panda_lift_pass.mp4",
      "title": "2. Franka Panda (7-DOF) — Lift",
      "status": "PASS",
      "caption": "Sai số bám đích 7,8 mm · Lực tiếp xúc đỉnh 10,1 N · Đã xuất sang LeRobotDataset v2.1."
    },
    {
      "src": "assets/ur5e_lift_pass.mp4",
      "title": "3. UR5e + Robotiq (6-DOF) — Cross-Embodiment",
      "status": "PASS",
      "caption": "Cùng 1 quy trình chuyển động người, tự động ánh xạ sang robot công nghiệp hãng khác (sai số 8,1 mm)."
    },
    {
      "src": "assets/panda_pickplace_can.mp4",
      "title": "4. Franka Panda — PickPlaceCan (Đóng gói · Đề bài 05)",
      "status": "PASS",
      "caption": "Tác vụ gắp - nâng qua vách - chia ngăn kho/sản xuất · PASS 5/5 · Sai số 8.78 mm."
    },
    {
      "src": "assets/vmimic_policy_unseen.mp4",
      "title": "5. V-Mimic Neural Policy tự hành trên vị trí Unseen",
      "status": "PASS",
      "caption": "Mạng neural học từ dữ liệu V-Mimic tự điều khiển vòng kín trên bố cục mới (Unseen Success: 91.7%)."
    },
    {
      "src": "assets/panda_reject_audit.mp4",
      "title": "6. Cổng Physics Gate chặn mẫu lỗi (Stress-Test Ep #003)",
      "status": "REJECT",
      "caption": "Mẫu cố tình lệch tâm kẹp bị MuJoCo Physics Gate chặn tự động và gửi telemetry cho VNPT V Swift Failure Reasoner chẩn đoán."
    },
    {
      "src": "assets/five_finger_dexhand_preview.mp4",
      "title": "7. Mở rộng Roadmap: Bàn tay Robot 5 Ngón 16-DoF (MuJoCo)",
      "status": "PASS",
      "caption": "Chứng minh 21 khớp tay MediaPipe tương thích mở rộng lên bàn tay 5 ngón (Mở tay -> Pinch -> Tripod -> Power Grasp); MVP ưu tiên kẹp 2 ngón để tối ưu chi phí SME Việt Nam."
    }
  ]
};

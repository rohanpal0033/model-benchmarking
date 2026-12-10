import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.checkpoint import checkpoint
from torchvision.models import resnet18
from ..builder import MODELS, build_backbone, build_neck, build_head
from ..basic import MDD
import gc


@MODELS.register_module
class UnifiedTrackNet(nn.Module):
    def __init__(self, backbone= None, neck= None, rstr_head= None, pi_head= None):
        super(UnifiedTrackNet, self).__init__()
        
        # 1. The original TrackNet model
        track_head = rstr_head
        if backbone is None or neck is None or track_head is None:
                raise ValueError(
                    "UnifiedTrackNet requires either tracknet_model or "
                    "backbone, neck, and head/rstr_head configs."
                )

        self.mdd = MDD()
        self.track_backbone = build_backbone(backbone)
        self.track_neck = build_neck(neck)
        self.track_head = build_head(track_head)

        # self.event_backbone = build_spatial_pyramid()  # ResNet18 bottleneck path
        self.heat = nn.Sequential(
            
            nn.Conv2d(3, 16, kernel_size=3, padding=1),
            nn.BatchNorm2d(16),
            nn.ReLU(inplace=True)
        )

        # 2. Your custom Pitch/Impact Head
        self.pi_head = build_head(pi_head)

    def forward(self, x, chunk_size=5, padding_mask=None):
        # x expected shape: (B * T, 13, H, W) or (B * T, 9, H, W)
        B_T = x.shape[0]
        device = next(self.parameters()).device
        
        heatmap_chunks = []
        reduced_spatial_chunks = []

        tracknet_requires_grad = self.training and any(
            p.requires_grad
            for module in (self.mdd, self.track_backbone, self.track_neck, self.track_head)
            for p in module.parameters()
        )
        
        # --- 1. SPATIAL TRACKING PASS (CHUNKS) ---
        with torch.set_grad_enabled(tracknet_requires_grad):
            for i in range(0, B_T, chunk_size):
                chunk = x[i : i + chunk_size].to(device)
                mvdr_attention = self.mdd(chunk)

                F1 = chunk[:, 0:3]
                F2 = chunk[:, 3:6]
                F3 = chunk[:, 6:9]
                att_12 = mvdr_attention[:, 0:2]
                att_23 = mvdr_attention[:, 2:4]

                mdd_chunk = torch.cat([
                    F1,
                    att_12,
                    F2,
                    att_23,
                    F3
                ], dim=1)

                track_features = self.track_backbone(mdd_chunk)
                refined_features = self.track_neck(track_features)
                decoder_heatmaps = self.track_head(refined_features, mvdr_attention)

                heatmap_chunks.append(decoder_heatmaps.detach().cpu())

                # Immediate per-chunk spatial compression (eliminates ~2 GB bottleneck tensor overhead)
                scaled_heat = F.interpolate(decoder_heatmaps, size=(36, 64), mode='bilinear', align_corners=False)
                heat_out = self.heat(scaled_heat)
                chunk_bottleneck = torch.cat([track_features["bottleneck"], heat_out], dim=1)

                r_chunk = self.pi_head.spatial_reduce(chunk_bottleneck)
                r_chunk = self.pi_head.sp_dropout(r_chunk)
                reduced_spatial_chunks.append(r_chunk.view(r_chunk.shape[0], -1))

                del chunk, mvdr_attention, F1, F2, F3, att_12, att_23, mdd_chunk
                del track_features, refined_features, scaled_heat, heat_out, chunk_bottleneck, r_chunk, decoder_heatmaps

        # --- 2. REASSEMBLE THE TIMELINE ---
        ball_out = torch.cat(heatmap_chunks, dim=0)                # (B*T, 3, H, W) on CPU
        del heatmap_chunks
        
        temporal_features = torch.cat(reduced_spatial_chunks, dim=0).to(device) # ~1.5 MB total
        del reduced_spatial_chunks

        # --- 3. TEMPORAL EVENT PASS ---
        B = B_T // self.pi_head.max_frames
        T = self.pi_head.max_frames
        temporal_features = temporal_features.view(B, T, self.pi_head.flatten_dim)

        if padding_mask is not None:
            if getattr(padding_mask, "device", None) != device:
                padding_mask = padding_mask.to(device)
            temporal_features = temporal_features * padding_mask.unsqueeze(-1).float()

        pitch_hidden, pitch_f, pitch_e = self.pi_head.pitch_branch(temporal_features, padding_mask)
        gate = torch.sigmoid(pitch_e).detach()
        pitch_hidden = pitch_hidden.detach()
        _, impact_f, impact_e = self.pi_head.impact_branch(temporal_features, padding_mask, context=pitch_hidden, context_gate=gate)
        
        return ball_out, pitch_f, impact_f, pitch_e, impact_e
    
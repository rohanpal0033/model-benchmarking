import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence
from ..builder import HEADS

MAX_FRAMES = 150

class MPSAdaptiveAvgPool2d(nn.Module):
    """
    AdaptiveAvgPool2d wrapper with Apple Silicon MPS compatibility.
    MPS currently throws RuntimeError if input spatial sizes are not evenly divisible
    by the output size. This wrapper detects when running on MPS with non-divisible sizes
    and evaluates the pool on CPU without degrading speed or accuracy.
    """
    def __init__(self, output_size):
        super().__init__()
        self.output_size = output_size
        self.pool = nn.AdaptiveAvgPool2d(output_size)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.device.type == "mps":
            _, _, h, w = x.shape
            oh, ow = (self.output_size, self.output_size) if isinstance(self.output_size, int) else self.output_size
            if h % oh != 0 or w % ow != 0:
                return self.pool(x.cpu()).to(x.device)
        return self.pool(x)


class TCNBlock(nn.Module):
    """
    Single causal-free dilated TCN layer with a residual connection.

    Conv1d(kernel=3, dilation=d) → GELU → Dropout → + residual → LayerNorm

    Padding = dilation * (kernel-1) // 2  so output length == input length
    for any dilation value.
    """

    def __init__(self, dim: int, dilation: int, kernel_size: int = 3, dropout: float = 0.1):
        super().__init__()
        padding = dilation * (kernel_size - 1) // 2
        self.conv    = nn.Conv1d(dim, dim, kernel_size=kernel_size,
                                 padding=padding, dilation=dilation)
        self.norm    = nn.LayerNorm(dim)
        self.act     = nn.GELU()
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (B, T, dim)
        residual = x
        x = x.transpose(1, 2)          # (B, dim, T) — Conv1d is channel-first
        x = self.conv(x)
        x = x.transpose(1, 2)          # (B, T, dim)
        return self.norm(self.dropout(self.act(x)) + residual)


class _Branch(nn.Module):
    """
    Temporal branch used for both pitch and impact prediction.

    Flow
    ----
    encode():   input_proj → pos_embed → TCN → self-attn  →  hidden (B, T, d)
    decode():   [gated cross-attn on pitch hidden] → frame head → top-k exist

    The pitch branch calls encode() then decode() with no context.
    The impact branch calls encode() then decode() with:
        context      = pitch_hidden  (used as K, V in cross-attn)
        context_gate = sigmoid(pitch_exist_logit).detach()
                       — closes the cross-attn when pitch didn't happen
                         (full toss, no-pitch clips) so impact relies only
                         on its own self-attention in those cases.

    Args
    ----
    in_dim:          flattened dim from spatial_reduce  (e.g. 2048)
    temporal_dim:    internal hidden size  (e.g. 128)
    dilations:       TCN dilation schedule
    num_heads:       MHA heads — temporal_dim must be divisible by this
    out_channels:    outputs per frame (keep at 1)
    dropout:         rate used throughout the branch
    topk:            k for top-k existence pooling
    use_cross_attn:  True for impact branch, False for pitch branch
    """

    def __init__(
        self,
        in_dim:         int,
        temporal_dim:   int,
        dilations:      list,
        num_heads:      int   = 8,
        out_channels:   int   = 1,
        dropout:        float = 0.1,
        topk:           int   = 3,
        use_cross_attn: bool  = False,
    ):
        super().__init__()
        self.topk           = topk
        self.use_cross_attn = use_cross_attn

        # Each branch projects independently so pitch and impact gradients
        # never compete for the same Linear weights.
        self.input_proj = nn.Sequential(
            nn.Linear(in_dim, temporal_dim),
            nn.LayerNorm(temporal_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # Learnable positional embedding — branch-specific
        self.pos_embedding = nn.Parameter(
            0.02 * torch.randn(1, MAX_FRAMES, temporal_dim)
        )

        # Dilated TCN: captures local temporal patterns at multiple scales
        self.tcn = nn.Sequential(
            *[TCNBlock(temporal_dim, d, dropout=dropout) for d in dilations]
        )

        # Self-attention: global frame-to-frame context
        self.self_attn      = nn.MultiheadAttention(
            embed_dim=temporal_dim, num_heads=num_heads,
            dropout=dropout, batch_first=True,
        )
        self.self_attn_norm = nn.LayerNorm(temporal_dim)

        # Cross-attention (impact branch only)
        # Q = impact hidden,  K = V = pitch hidden
        # The gate scalar multiplied onto ca_out before the residual add
        # means: when gate≈0 (no pitch / full toss), this entire block
        # contributes nothing and impact falls back to self-attn only.
        if use_cross_attn:
            self.cross_attn      = nn.MultiheadAttention(
                embed_dim=temporal_dim, num_heads=num_heads,
                dropout=dropout, batch_first=True,
            )
            self.cross_attn_norm = nn.LayerNorm(temporal_dim)

        self.tcn2 = TCNBlock(temporal_dim, dilation=1, dropout=dropout)  # final smoothing

        # Per-frame prediction head
        self.frame_head = nn.Sequential(
            nn.Linear(temporal_dim, temporal_dim),   # wider first layer
            nn.LayerNorm(temporal_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(temporal_dim, 64),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(64, out_channels),
        )

        self.dropout = nn.Dropout(dropout)

    # ------------------------------------------------------------------

    def _topk_pool(
        self,
        logits:       torch.Tensor,        # (B, T)
        padding_mask: torch.Tensor | None,
    ) -> torch.Tensor:                     # (B, 1)
        """
        Average the top-k frame logits → clip-level existence logit.

        Tying exist to frame logits means the frame head must be sharp to
        satisfy both losses simultaneously — no disconnected exist branch
        that can drift independently.

        Padded positions are masked to -1e4 so they are never selected.
        """
        if padding_mask is not None:
            logits = logits.masked_fill(~padding_mask.bool(), -1e4)
        k    = min(self.topk, logits.size(1))
        topk = torch.topk(logits, k=k, dim=1).values   # (B, k)
        return topk.mean(dim=1, keepdim=True)           # (B, 1)

    # ------------------------------------------------------------------

    def encode(
        self,
        x:            torch.Tensor,        # (B, T, in_dim)
        padding_mask: torch.Tensor | None, # (B, T)
    ) -> torch.Tensor:                     # (B, T, temporal_dim)
        """
        Shared spatial → temporal encoding path.
        Returns hidden states that pitch passes to impact as cross-attn context.
        """
        B, T, _ = x.shape

        x = self.input_proj(x)                              # (B, T, temporal_dim)
        x = x + self.pos_embedding[:, :T, :]               # positional encoding

        # Zero padded positions after embedding so they carry no information
        if padding_mask is not None:
            x = x * padding_mask.unsqueeze(-1).float()

        x = self.tcn(x)                                     # (B, T, temporal_dim)

        # Self-attention
        kpm          = ~padding_mask if padding_mask is not None else None
        sa_out, _    = self.self_attn(x, x, x, key_padding_mask=kpm)
        x            = self.self_attn_norm(x + self.dropout(sa_out))



        return x                                            # (B, T, temporal_dim)

    # ------------------------------------------------------------------

    def decode(
        self,
        x:            torch.Tensor,             # (B, T, temporal_dim) — from encode()
        padding_mask: torch.Tensor | None,
        context:      torch.Tensor | None,      # pitch hidden — K, V for cross-attn
        context_gate: torch.Tensor | None,      # (B, 1) sigmoid(pitch_exist).detach()
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """
        Optional gated cross-attention then frame-level prediction.

        Gating logic
        ------------
        gate = sigmoid(pitch_exist_logit)  in [0, 1]

        cross_attn_output  ×  gate(B,1,1)
          gate ≈ 1  (pitch exists)   → full cross-attn context flows through
          gate ≈ 0  (no pitch / full toss)  → cross-attn zeroed, self-attn only

        The gate is detached so the impact branch cannot backprop through
        pitch_exist — only the pitch branch's own losses shape pitch_exist.
        """
        if self.use_cross_attn and context is not None:
            kpm          = ~padding_mask if padding_mask is not None else None
            ca_out, _    = self.cross_attn(
                x, context, context, key_padding_mask=kpm
            )                                               # (B, T, temporal_dim)

            if context_gate is not None:
                # (B, 1) → (B, 1, 1) to broadcast over T and temporal_dim
                ca_out = ca_out * context_gate.unsqueeze(1)

            x = self.cross_attn_norm(x + self.dropout(ca_out))
        x = self.tcn2(x)                                       # (B, T, temporal_dim)

        frame_logits = self.frame_head(x)                   # (B, T, out_channels)
        exist_logit  = self._topk_pool(
            frame_logits.squeeze(-1), padding_mask
        )                                                   # (B, 1)

        return frame_logits, exist_logit

    # ------------------------------------------------------------------

    def forward(
        self,
        x:            torch.Tensor,
        padding_mask: torch.Tensor | None = None,
        context:      torch.Tensor | None = None,
        context_gate: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Returns
        -------
        hidden       : (B, T, temporal_dim)  — for pitch to pass as context
        frame_logits : (B, T, out_channels)
        exist_logit  : (B, 1)
        """
        hidden                   = self.encode(x, padding_mask)
        frame_logits, exist_logit = self.decode(
            hidden, padding_mask, context=context, context_gate=context_gate
        )
        
        return hidden, frame_logits, exist_logit


# ---------------------------------------------------------------------------
# PI_head: spatial reduce + dual branch with gated cross-attention
# ---------------------------------------------------------------------------
@HEADS.register_module
class PIHead(nn.Module):
    """
    Pitch / Impact prediction head.

    Expects concatenated event features as input:
        post-MDD 13 channels + ResNet bottleneck 512 channels + decoder heatmaps 3 channels
        → (B*T, 528, H/32, W/32)  e.g. (B*T, 528, 9, 16) for 288×512 frames

    Architecture
    ------------
    spatial_reduce  (B*T, 528, 9, 16) → (B*T, flatten_dim)
        │
        ├─ Pitch branch (dilations 1,2,4,8 · topk=3)
        │     encode() → pitch_hidden
        │     decode() → pitch_frames, pitch_exist
        │
        └─ Impact branch (dilations 1,2,4 · topk=2)
              encode() → impact_hidden
              decode(context=pitch_hidden,
                     gate=sigmoid(pitch_exist).detach())
                   → impact_frames, impact_exist

    Gated cross-attention behaviour per clip type
    ----------------------------------------------
    Normal delivery  gate≈1  full pitch context → impact
    Full toss        gate≈0  cross-attn silenced → impact self-attn only
    No impact        gate≈1  gate on; frame loss skipped by TemporalGaussianCELoss
    Dead ball        gate≈0  both frame losses skipped; only exist BCE fires

    Args
    ----
    in_channels:   concatenated feature channels  (default 528)
    out_channels:  logits per frame — keep at 1
    max_frames:    T — used to fold B*T → (B, T)
    temporal_dim:  hidden size inside each branch  (default 128 for CPU)
    dropout:       applied in spatial_reduce and (scaled) in branches
    """

    def __init__(
        self,
        in_channels:  int   = 528,
        out_channels: int   = 1,
        max_frames:   int   = MAX_FRAMES,
        temporal_dim: int   = 256,
        dropout:      float = 0.25,
    ):
        super().__init__()
        self.max_frames   = max_frames
        self.temporal_dim = temporal_dim

        # ------------------------------------------------------------------
        # spatial_reduce
        # Concatenated event features give (B*T, 528, 9, 16) for a 288×512 input.
        # Pointwise conv halves channels cheaply, then AdaptiveAvgPool2d
        # collapses to a fixed 4×4 regardless of input resolution.
        # ------------------------------------------------------------------
        reduced_ch = in_channels // 4
        self.spatial_reduce = nn.Sequential(
            nn.Conv2d(in_channels, in_channels,3, padding=1),
            nn.BatchNorm2d(in_channels),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2, 2),                     # ½H, ½W

            nn.Conv2d(in_channels, in_channels // 2, 3, padding=1),
            nn.BatchNorm2d(in_channels // 2),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2, 2),                     # ¼H, ¼W

            nn.Conv2d(in_channels // 2, in_channels //4, 3, padding=1),
            nn.BatchNorm2d(in_channels // 4),
            nn.ReLU(inplace=True),
            MPSAdaptiveAvgPool2d((4, 4)),                     # ⅛H, ⅛W  → 4×8
        ) 

        self.flatten_dim = reduced_ch * 4 * 4                # = 162 * 16 = 2592
        self.sp_dropout  = nn.Dropout(dropout)

        branch_dropout = dropout * 0.4                       # 0.1 inside branches

        # ------------------------------------------------------------------
        # Pitch branch
        # Wider dilation stack (1,2,4,8) — effective receptive field ~30 frames
        # suits the 5-10 frame bowling wind-up.
        # topk=3: release spans ~2-3 frames.
        # ------------------------------------------------------------------
        self.pitch_branch = _Branch(
            in_dim         = self.flatten_dim,
            temporal_dim   = temporal_dim,
            dilations      = [1, 2, 4, 8],
            num_heads      = 8,
            out_channels   = out_channels,
            dropout        = branch_dropout,
            topk           = 3,
            use_cross_attn = False,
        )

        # ------------------------------------------------------------------
        # Impact branch
        # Tighter dilation stack (1,2,4) — effective receptive field ~15 frames
        # preserves the 1-2 frame contact spike without smearing it.
        # topk=2: contact is a single frame.
        # use_cross_attn=True: cross-attends to pitch hidden states, gated by
        # sigmoid(pitch_exist) so full-toss / no-pitch clips are handled cleanly.
        # ------------------------------------------------------------------
        self.impact_branch = _Branch(
            in_dim         = self.flatten_dim,
            temporal_dim   = temporal_dim,
            dilations      = [1, 2, 4],
            num_heads      = 8,
            out_channels   = out_channels,
            dropout        = branch_dropout,
            topk           = 2,
            use_cross_attn = True,
        )

    # ------------------------------------------------------------------

    def forward(
        self,
        x: torch.Tensor,                # (B*T, in_channels, H, W)
        padding_mask: torch.Tensor | None, # (B, T)  True = real frame
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Returns
        -------
        pitch_frames  : (B, T, out_channels)
        impact_frames : (B, T, out_channels)
        pitch_exist   : (B, 1)
        impact_exist  : (B, 1)
        """
        BT, C, H, W = x.shape
        B = BT // self.max_frames
        T = self.max_frames

        # Shared spatial compression
        x = self.spatial_reduce(x)                          # (B*T, 162, 4, 4)
        x = self.sp_dropout(x)
        x = x.view(BT, -1)                                  # (B*T, 2592)
        x = x.view(B, T, self.flatten_dim)                  # (B, T, 2592)

        # Mask padded frames before any temporal processing
        if padding_mask is not None:
            x = x * padding_mask.unsqueeze(-1).float()

        # ── STEP 1: Pitch branch runs first ──────────────────────────────
        # encode() produces pitch_hidden which is passed as cross-attn
        # context to the impact branch.
        pitch_hidden, pitch_frames, pitch_exist = self.pitch_branch(
            x, padding_mask
        )

        # ── STEP 2: Derive the gate from pitch existence ──────────────────
        # sigmoid maps pitch_exist logit → [0, 1]
        # .detach() is critical: the gate is a routing signal only.
        # Impact branch gradients must NOT flow back through pitch_exist —
        # only the pitch branch's own losses shape that value.
        gate = torch.sigmoid(pitch_exist).detach()          # (B, 1)
        pitch_hidden = pitch_hidden.detach()  # (B, T, temporal_dim) — no impact gradients through pitch hidden

        # ── STEP 3: Impact branch cross-attends to pitch ──────────────────
        # context=pitch_hidden  →  used as K, V in cross-attn
        # context_gate=gate     →  scales ca_out before residual add
        #   gate≈1  normal delivery  full context
        #   gate≈0  full toss        cross-attn silenced, self-attn only
        _, impact_frames, impact_exist = self.impact_branch(
            x, padding_mask,
            context      = pitch_hidden,
            context_gate = gate,
        )

        return pitch_frames, impact_frames, pitch_exist, impact_exist
    

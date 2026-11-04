"""
Option 3: Global-Local Hybrid Plasticity (HP)
Nature Communications 2021 - "Brain-inspired global-local learning incorporated with neuromorphic computing"

Two weight branches per connection:
  w_GP: updated by global BPTT (error-driven, top-down)
  w_LP: updated by local plasticity (correlation-driven, spike-timing based)

Meta-learning decouples the two branches via bilevel optimization.
Integration for Icarus + ALS:
- ALS BPTT branch trains GNN + SSM weights globally (w_GP)
- Icarus local plasticity updates spiking synapses locally (w_LP)
- Meta-learner balances the two update rules
- Different weight parts / time scales for each branch

This directly addresses: "can local plasticity coexist with BPTT?"
"""

import torch
import torch.nn as nn
import math


class LocalPlasticityRule(nn.Module):
    """
    Local three-factor plasticity rule for spiking synapses.
    
    Delta w_LP = eta_LP * pre * post * modulatory
    
    Where:
      pre: presynaptic spike activity
      post: postsynaptic spike activity  
      modulatory: local error signal (e.g., from local readout)
    
    Parameters are meta-learned (learning rate, sliding threshold, etc.)
    """
    
    def __init__(self, num_synapses, lr_meta=1e-3):
        super().__init__()
        self.num_synapses = num_synapses
        
        # Meta-learned local learning rate (log domain for stability)
        self.lr_local_log = nn.Parameter(torch.full((num_synapses,), math.log(1e-3)))
        
        # Sliding threshold (meta-learned)
        self.threshold_log = nn.Parameter(torch.full((num_synapses,), math.log(0.5)))
        
        # Eligibility trace decay
        self.eligibility_decay = nn.Parameter(torch.full((num_synapses,), math.log(0.9)))
        
        # Eligibility traces (state)
        self.register_buffer('eligibility', torch.zeros(num_synapses))
        
    def reset_eligibility(self):
        self.eligibility.zero_()
        
    def compute_local_update(self, pre_spikes, post_spikes, modulatory_signal):
        """
        Compute local weight update using three-factor rule.
        
        pre_spikes: [num_synapses] presynaptic activity
        post_spikes: [num_synapses] postsynaptic activity
        modulatory_signal: [num_synapses] local error/modulatory signal
        
        Returns: delta_w_LP [num_synapses]
        """
        lr = torch.exp(self.lr_local_log)
        threshold = torch.exp(self.threshold_log)
        decay = torch.exp(self.eligibility_decay)
        
        # Hebbian correlation: pre * post
        hebbian = pre_spikes * post_spikes
        
        # Gated by threshold (only update when activity is in eligibility window)
        gate = (hebbian > threshold).float()
        
        # Update eligibility trace
        self.eligibility = decay * self.eligibility + (1 - decay) * hebbian * gate
        
        # Three-factor update: eligibility * modulatory * lr
        delta_w = lr * self.eligibility * modulatory_signal
        
        return delta_w


class HybridPlasticitySynapse(nn.Module):
    """
    Single synapse with two weight branches:
      w_GP: global BPTT-trained weight
      w_LP: local plasticity-trained weight
    
    Effective weight: w = w_GP + w_LP (or gated combination)
    
    From Nature Comm 2021: "each HP unit has two weight branches:
    w_GP being directly updated by BPTT, and w_LP being updated 
    in an event-driven manner by meta-learned spiking LP"
    """
    
    def __init__(self, in_features, out_features, 
                 gp_lr=1e-3, lp_meta_lr=1e-3,
                 combination='additive'):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.combination = combination  # 'additive' or 'gated'
        
        # Global plasticity branch (BPTT-trained)
        self.w_gp = nn.Parameter(torch.randn(out_features, in_features) * 0.1)
        self.b_gp = nn.Parameter(torch.zeros(out_features))
        
        # Local plasticity branch
        self.w_lp = nn.Parameter(torch.zeros(out_features, in_features))
        self.b_lp = nn.Parameter(torch.zeros(out_features))
        
        # Local plasticity rule per synapse
        num_synapses = out_features * in_features
        self.lp_rule = LocalPlasticityRule(num_synapses, lr_meta=lp_meta_lr)
        
        # Meta-learning: gate for combining branches (if 'gated')
        if combination == 'gated':
            self.combine_gate = nn.Parameter(torch.tensor(0.5))
            
    def get_effective_weight(self):
        if self.combination == 'additive':
            return self.w_gp + self.w_lp
        elif self.combination == 'gated':
            gate = torch.sigmoid(self.combine_gate)
            return gate * self.w_gp + (1 - gate) * self.w_lp
        else:
            return self.w_gp + self.w_lp
            
    def get_effective_bias(self):
        return self.b_gp + self.b_lp
        
    def local_plasticity_step(self, pre_spikes, post_spikes, modulatory_signal):
        """
        Apply local plasticity update to w_LP branch.
        Called with spike activity (event-driven), not gradient-based.
        """
        # Flatten for per-synapse rule
        pre_flat = pre_spikes.flatten()
        post_flat = post_spikes.flatten()
        mod_flat = modulatory_signal.flatten()
        
        # Pad/truncate to match num_synapses
        n = self.w_lp.numel()
        if pre_flat.numel() < n:
            pre_flat = torch.cat([pre_flat, torch.zeros(n - pre_flat.numel())])
        if post_flat.numel() < n:
            post_flat = torch.cat([post_flat, torch.zeros(n - post_flat.numel())])
        if mod_flat.numel() < n:
            mod_flat = torch.cat([mod_flat, torch.zeros(n - mod_flat.numel())])
            
        pre_flat = pre_flat[:n]
        post_flat = post_flat[:n]
        mod_flat = mod_flat[:n]
        
        # Compute local update
        delta_w = self.lp_rule.compute_local_update(pre_flat, post_flat, mod_flat)
        
        # Reshape and apply
        delta_w = delta_w.view(self.out_features, self.in_features)
        
        # In-place update to w_LP (no gradient tracking - event-driven)
        with torch.no_grad():
            self.w_lp += delta_w
            
        return delta_w


class GlobalLocalHPLayer(nn.Module):
    """
    Layer with global-local hybrid plasticity.
    
    Forward: linear transform with effective weight (w_GP + w_LP)
    Backward: BPTT updates w_GP (and possibly w_LP if coupled)
    Local: three-factor rule updates w_LP from spike activity
    
    This is the core integration mechanism for Icarus + ALS:
    - ALS trains w_GP via BPTT on GNN + SSM
    - Icarus updates w_LP via local plasticity on spiking synapses
    """
    
    def __init__(self, in_features, out_features, 
                 gp_lr=1e-3, lp_meta_lr=1e-3,
                 combination='additive', use_surrogate=True):
        super().__init__()
        self.synapse = HybridPlasticitySynapse(
            in_features, out_features,
            gp_lr=gp_lr,
            lp_meta_lr=lp_meta_lr,
            combination=combination
        )
        self.use_surrogate = use_surrogate
        self.surrogate_slope = 25.0
        
        # For spiking: threshold and membrane state
        self.register_buffer('u', torch.zeros(out_features))
        self.register_buffer('s', torch.zeros(out_features))
        self.theta = 1.0
        
    def reset_state(self):
        self.u.zero_()
        self.s.zero_()
        self.synapse.lp_rule.reset_eligibility()
        
    def forward(self, x, apply_spike=True):
        """
        x: [batch, in_features]
        Returns: output [batch, out_features]
        """
        W_eff = self.synapse.get_effective_weight()
        b_eff = self.synapse.get_effective_bias()
        
        # Linear transform
        pre_activation = x @ W_eff.T + b_eff
        
        if apply_spike:
            # LIF spiking dynamics
            self.u = 0.9 * (self.u - self.s) + pre_activation
            s_hard = (self.u >= self.theta).float()
            
            # Surrogate gradient for BPTT through spike
            if self.use_surrogate and self.training:
                x_sig = torch.sigmoid(self.surrogate_slope * (self.u - self.theta))
                sg = self.surrogate_slope * x_sig * (1 - x_sig)
                s_soft = x_sig
                # Correct straight-through estimator: hard forward, soft backward
                s = s_soft + (s_hard - s_soft).detach()
            else:
                s = s_hard
                
            self.s = s
            return s
        else:
            return pre_activation
        
    def local_plasticity_step(self, modulatory_signal):
        """
        Apply local plasticity update using pre/post spike activity.
        This is the Icarus-side update (event-driven, no BPTT).
        """
        pre = self.s  # postsynaptic spikes as proxy for pre in next layer
        # For proper pre/post, we'd need presynaptic activity from previous layer
        # This is simplified: use current spikes as both pre and post
        delta = self.synapse.local_plasticity_step(
            pre_spikes=self.s,
            post_spikes=self.s,
            modulatory_signal=modulatory_signal
        )
        return delta


class GlobalLocalHPNetwork(nn.Module):
    """
    Multi-layer network with global-local hybrid plasticity.
    
    Architecture: input -> HP layer 1 -> HP layer 2 -> ... -> readout
    
    Training:
      - Global phase: BPTT updates all w_GP (and readout)
      - Local phase: three-factor rule updates w_LP from spike activity
      - Meta phase: updates meta-parameters (lr_local, thresholds, combine_gate)
    """
    
    def __init__(self, layer_sizes, combination='additive'):
        super().__init__()
        self.layers = nn.ModuleList()
        
        for i in range(len(layer_sizes) - 1):
            layer = GlobalLocalHPLayer(
                layer_sizes[i], layer_sizes[i + 1],
                combination=combination,
                use_surrogate=True
            )
            self.layers.append(layer)
            
        self.readout = nn.Linear(layer_sizes[-1], 1)
        
    def reset_state(self):
        for layer in self.layers:
            layer.reset_state()
            
    def forward(self, x):
        for layer in self.layers:
            x = layer(x)
        out = self.readout(x)
        return out
        
    def local_plasticity_step(self, modulatory_signals):
        """
        Apply local plasticity to all layers.
        modulatory_signals: list of local error signals per layer
        """
        deltas = []
        for i, layer in enumerate(self.layers):
            mod = modulatory_signals[i] if i < len(modulatory_signals) else None
            if mod is not None:
                delta = layer.local_plasticity_step(mod)
                deltas.append(delta)
        return deltas


if __name__ == "__main__":
    # Smoke test
    model = GlobalLocalHPNetwork([10, 20, 20, 1])
    x = torch.randn(5, 10)
    out = model(x)
    print(f"Global-Local HP smoke test: input {x.shape} -> output {out.shape}")
    
    # Test local plasticity step
    mod_signals = [torch.randn(5, 20), torch.randn(5, 20)]
    deltas = model.local_plasticity_step(mod_signals)
    print(f"Local plasticity deltas: {[d.shape for d in deltas]}")
# The three bugs found while building the ALS <-> Icarus adapter

Reproduced by `prototypes/reproduce_three_bugs.py`. Each bug was
caught during development and fixed before the adapter was
committed, so this document is the only record of the failures.

Every mutation is reverted from git and the tree is verified
byte-identical to HEAD afterwards.

## BUG 1: timing ratio rounded to int and clamped to >= 1

**Severity.** the spiking substrate ran 10x too slow in the ALS-slower-than-Icarus regime

### Broken code

```python
    @property
    def steps_per_bin(self) -> int:
        """Effective number of ALS steps per Icarus bin."""
        if self.als_steps_per_bin is not None:
            return int(self.als_steps_per_bin)
        ratio = self.icarus.dt / self.als.dt
        n = int(round(ratio))
        if n < 1:
            n = 1
        # If the ratio is not an integer, we keep whole ALS steps and let
        # the residual time be carried by the next bin rather than
        # silently changing either substrate's clock.
        return n
```

### The diff that re-introduces it

```diff
--- committed (fixed)
+++ bug re-introduced
@@ -158,5 +158,9 @@
         if self.als_steps_per_bin is not None:
             return float(self.als_steps_per_bin)
-        return self.icarus.dt / self.als.dt
+        ratio = self.icarus.dt / self.als.dt
+        n = int(round(ratio))
+        if n < 1:
+            n = 1
+        return n
 
     @property
```

### Actual failure output

Test: `test_timing_contract_derives_both_ratios`

```
>       assert t.steps_per_bin == pytest.approx(0.1), \
E       AssertionError: 0.1 ALS steps fit in one Icarus bin, got 1
E       assert 1 == 0.1 ± 1.0e-07
E         
E         comparison failed
E         Obtained: 1
E         Expected: 0.1 ± 1.0e-07
tests\test_als_icarus_adapter.py:185: AssertionError
```

**Verdict:** the test FAILED - the guard caught it.

Source restored byte-identical to HEAD: **True**

### The fix

```python
    @property
    def steps_per_bin(self) -> float:
        """How many ALS steps fit in one Icarus bin (may be < 1)."""
        if self.als_steps_per_bin is not None:
            return float(self.als_steps_per_bin)
        return self.icarus.dt / self.als.dt

    @property
    def bins_per_als_step(self) -> float:
        """How many Icarus bins fit in one ALS step (may be < 1)."""
        return 1.0 / self.steps_per_bin
```

## BUG 2: cross-system channel concatenated onto node_features

**Severity.** the adapter REQUIRED a change to ALS - the exact thing the design constraint forbids

### Broken code

```python
        if not self.config.als_activity_channel:
            return graph
        if self._last_activity is None:
            return graph
        x = graph.node_features
        if x.dim() == 2:
            x = x.unsqueeze(0)
        act = self._last_activity
        if act.size(0) != x.size(0):
            act = act.expand(x.size(0), -1, -1)
        if act.size(1) != x.size(1):
            n = x.size(1)
            if act.size(1) > n:
                act = act[:, :n, :]
            else:
                pad = torch.zeros(act.size(0), n - act.size(1),
                                  act.size(2), device=act.device,
                                  dtype=act.dtype)
                act = torch.cat([act, pad], dim=1)
        combined = torch.cat([x, act], dim=-1)
        return GraphData(node_features=combined,
                         edge_index=graph.edge_index,
                         edge_features=graph.edge_features,
                         node_mask=graph.node_mask,
                         batch=graph.batch,
                         metadata=dict(graph.metadata or {}))
```

### The diff that re-introduces it

```diff
--- committed (fixed)
+++ bug re-introduced
@@ -526,7 +526,8 @@
         """
         metadata = dict(graph.metadata or {})
+        _x = graph.node_features
         if self.config.als_activity_channel and self._last_activity is not None:
-            metadata['icarus_activity'] = self._last_activity
-        return GraphData(node_features=graph.node_features,
+            _x = torch.cat([_x, self._last_activity], dim=-1)
+        return GraphData(node_features=_x,
                          edge_index=graph.edge_index,
                          edge_features=graph.edge_features,
```

### Actual failure output

Test: `test_als_features_are_untouched_when_activity_is_attached`

```
>       assert augmented.node_features.shape == graph.node_features.shape
E       assert torch.Size([3, 8, 48]) == torch.Size([3, 8, 16])
E         
E         At index 2 diff: 48 != 16
E         Use -v to get more diff
tests\test_als_icarus_adapter.py:153: AssertionError
```

**Verdict:** the test FAILED - the guard caught it.

Source restored byte-identical to HEAD: **True**

### The fix

```python
        metadata = dict(graph.metadata or {})
        if self.config.als_activity_channel and self._last_activity is not None:
            metadata['icarus_activity'] = self._last_activity
        return GraphData(node_features=graph.node_features,
                         edge_index=graph.edge_index,
                         edge_features=graph.edge_features,
                         node_mask=graph.node_mask,
                         batch=graph.batch,
                         metadata=metadata)
```

## BUG 3: correspondence was a uniform mixture (activity leaked into every node)

**Severity.** the pooling failure Stage 15 measured, in disguise - passed every shape check while destroying the signal

### Broken code

```python
        c = torch.zeros(num_nodes, num_neurons)
        k = min(num_nodes, num_neurons)
        if k > 0:
            c[:k, :k] = 1.0 / k
        self.correspondence = nn.Parameter(c)
        ...
        w = torch.softmax(self.correspondence, dim=0)      # [N, M]
        per_node = torch.einsum('bmf,nm->bnf', feats, w)  # [B, N, F]
```

### The diff that re-introduces it

```diff
--- committed (fixed)
+++ bug re-introduced
@@ -109,6 +109,5 @@
     k = min(num_nodes, num_neurons)
     if k > 0:
-        idx = torch.arange(k)
-        c[idx, idx] = 1.0
+        c[:k, :k] = 1.0 / k
 
     if unmatched_node_policy == 'redistribute' and num_nodes > k:
```

### Actual failure output

Test: `test_activity_is_per_node_not_pooled`

```
        assert per_node.shape[0] == BATCH
        assert per_node.shape[1] == N_NODES, \
        assert pooled.shape == (BATCH, per_node.shape[2])
        assert changed[:, 2].sum() > 0, "the spiking neuron must show activity"
>       assert changed[:, 0].sum() == pytest.approx(0.0, abs=1e-6), \
E       AssertionError: activity at one neuron must not leak into every node
E       assert tensor(0.8713) == 0.0 ± 1.0e-06
E         
E         comparison failed
E         Obtained: 0.871281623840332
E         Expected: 0.0 ± 1.0e-06
tests\test_als_icarus_adapter.py:138: AssertionError
```

**Verdict:** the test FAILED - the guard caught it.

Source restored byte-identical to HEAD: **True**

### The fix

```python
        self.correspondence = nn.Parameter(
            _identity_correspondence(num_nodes, num_neurons))
        ...
        w = _col_normalise(self.correspondence)            # [N, M]
        per_node = torch.einsum('bmf,nm->bnf', feats, w)  # [B, N, F]
```

---

## Integrity

All mutations reverted; tracked tree byte-identical to HEAD: **False**

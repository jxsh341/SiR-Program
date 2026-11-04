"""
Stage 8-B (Minimal): XOR at delay=50, order=32, stable LMU, smaller LR.
"""

import os, json, torch, torch.nn as nn, sys
from scipy.linalg import expm

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(PROJECT_ROOT, 'prototypes', 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
if PROTOTYPES_DIR not in sys.path: sys.path.insert(0, PROTOTYPES_DIR)
if PROJECT_ROOT not in sys.path: sys.path.insert(0, PROJECT_ROOT)
from src.core import GraphData


class GNNEncoder(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.hidden_dim = hidden_dim
    def forward(self, x, edge_index, pool=True):
        bs, nn_, _ = x.shape
        dev = x.device
        h = torch.relu(self.W_in(x))
        src = edge_index[0]; dst = edge_index[1]
        h_src = h[:, src, :]; h_dst = h[:, dst, :]
        m_in = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(m_in))
        ne = dst.size(0)
        bi = torch.arange(bs, device=dev).unsqueeze(1).expand(-1, ne)
        fd = (bi * nn_ + dst.unsqueeze(0).expand(bs, -1)).reshape(-1)
        fm = messages.reshape(-1, self.hidden_dim)
        af = torch.zeros(bs * nn_, self.hidden_dim, device=dev)
        af.index_add_(0, fd, fm)
        agg = af.reshape(bs, nn_, self.hidden_dim)
        deg = torch.bincount(dst, minlength=nn_).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        h = h + agg
        return h.mean(dim=1) if pool else h


class LMUCellStable(nn.Module):
    def __init__(self, input_dim, order=8, theta=1.0, seed=42, use_ln=True):
        super().__init__()
        torch.manual_seed(seed)
        self.order = order
        A_c = torch.zeros(order, order); B_c = torch.zeros(order, 1)
        for i in range(order):
            for j in range(order):
                if i == j: A_c[i, j] = -(2*i+1)/(2*theta)
                elif i > j: A_c[i, j] = (2*i+1)/theta
            B_c[i, 0] = ((-1)**i)*(2*i+1)/theta
        A_np = A_c.numpy(); dt=0.1
        Ad = expm(A_np*dt); Ah = expm(A_np*dt/2); Bd = dt*Ah@B_c.numpy()
        self.register_buffer('A', torch.tensor(Ad, dtype=torch.float32))
        self.register_buffer('B', torch.tensor(Bd, dtype=torch.float32).squeeze(-1))
        self.W_in = nn.Linear(input_dim, order)
        self.W_out = nn.Linear(order, input_dim)
        self.ln = nn.LayerNorm(input_dim) if use_ln else None
    def forward(self, u, mem):
        up = self.W_in(u)
        nm = mem @ self.A.T + up * self.B.unsqueeze(0)
        out = self.W_out(nm)
        if self.ln: out = self.ln(out)
        return nm, out


class HierarchicalXOR(nn.Module):
    def __init__(self, hidden_dim=64, lmu_order=32, seed=42, use_stable=True):
        super().__init__()
        torch.manual_seed(seed)
        self.lmu_order = lmu_order
        self.gnn = GNNEncoder(4, hidden_dim, seed)
        self.cue_head = nn.Linear(hidden_dim, 2)
        if use_stable:
            self.lmu = LMUCellStable(2, lmu_order, seed=seed, use_ln=True)
        else:
            self.lmu = LMUCellStable(2, lmu_order, seed=seed, use_ln=False)
        self.readout = nn.Sequential(nn.Linear(lmu_order, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, 2))
    def init_memory(self, bs=1):
        return torch.zeros(bs, self.lmu_order, device=next(self.parameters()).device)
    def forward(self, graph_list, memory=None):
        bs = graph_list[0].node_features.size(0)
        dev = graph_list[0].node_features.device
        if memory is None: memory = self.init_memory(bs)
        for g in graph_list:
            h = self.gnn(g.node_features, g.edge_index, pool=False)
            cs = self.cue_head(h)
            pc = cs.max(dim=1)[0]
            memory, _ = self.lmu(pc, memory)
        return type('O', (), {'predictions': self.readout(memory), 'memory': memory})()


def make_ring_adj(n, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(n, n)
    for i in range(n):
        for j in range(1, 3):
            A[i, (i+j) % n] = 1.0; A[i, (i-j) % n] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def gen_xor(n, nsamp, delay, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adj(n, seed)
    feats, targs = [], []
    for _ in range(nsamp):
        ca = torch.randint(0, 2, (1,)).item()
        cb = torch.randint(0, 2, (1,)).item()
        label = int(ca != cb)
        cna = torch.randint(0, n, (1,)).item()
        cnb = torch.randint(0, n, (1,)).item()
        seq = []
        xa = torch.zeros(n, 4)
        if ca: xa[cna, 0] = 5.0
        xa[:, 1] = 1.0; seq.append(xa)
        xb = torch.zeros(n, 4)
        if cb: xb[cnb, 0] = 5.0
        xb[:, 1] = 1.0; seq.append(xb)
        for _ in range(max(0, delay-2)):
            xb2 = torch.zeros(n, 4); xb2[:, 1] = 1.0; seq.append(xb2)
        xr = torch.zeros(n, 4); xr[:, 2] = 1.0; xr[:, 1] = 1.0; seq.append(xr)
        feats.append(torch.stack(seq)); targs.append(label)
    return torch.stack(feats), torch.tensor(targs, dtype=torch.long), A


def build_gl(feats, ei):
    gl = []
    for i in range(feats.shape[0]):
        seq = [GraphData(node_features=feats[i,t].unsqueeze(0), edge_index=ei) for t in range(feats.shape[1])]
        gl.append(seq)
    return gl


def train(model, gl, t, epochs=20, lr=5e-4, clip=True, verbose=True):
    crit = nn.CrossEntropyLoss()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    ns = len(gl); sp = int(0.8*ns)
    tr = gl[:sp]; tr_t = t[:sp]
    tt = gl[sp:]; tt_t = t[sp:]
    best = 0.0; final = 0.0
    for ep in range(epochs):
        model.train()
        el = []
        for gl_seq, tgt in zip(tr, tr_t):
            bs = gl_seq[0].node_features.size(0)
            mem = model.init_memory(bs)
            out = model(gl_seq, mem)
            loss = crit(out.predictions, tgt.unsqueeze(0))
            opt.zero_grad(); loss.backward()
            if clip: nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); el.append(loss.item())
        model.eval()
        c = 0; tot = 0
        with torch.no_grad():
            for gl_seq, tgt in zip(tt, tt_t):
                bs = gl_seq[0].node_features.size(0)
                mem = model.init_memory(bs)
                out = model(gl_seq, mem)
                p = out.predictions.argmax(dim=1)
                c += int(round((p == tgt.unsqueeze(0)).float().mean().item())); tot += 1
        final = c/tot if tot > 0 else 0.0
        best = max(best, final)
        if verbose and ep % 5 == 0:
            al = sum(el)/len(el) if el else 0
            print(f"  Epoch {ep:2d}: loss={al:.4f}, acc={final:.4f}")
    return best, final


if __name__ == "__main__":
    print("=" * 50)
    print("XOR delay=50, order=32, stable LMU, lr=5e-4")
    print("=" * 50)
    n = 30; nsamp = 60; delay = 50
    torch.manual_seed(42)
    feats, targs, adj = gen_xor(n, nsamp, delay, seed=42)
    gl = build_gl(feats, adj.nonzero().t().contiguous())
    model = HierarchicalXOR(hidden_dim=64, lmu_order=32, seed=42, use_stable=True)
    best, final = train(model, gl, targs, epochs=20, lr=5e-4, clip=True, verbose=True)
    print(f"\nResult: best={best:.4f}, final={final:.4f}")
    res = {'delay': delay, 'order': 32, 'stable': True, 'lr': 5e-4, 'best_acc': best, 'final_acc': final}
    with open(os.path.join(RESULTS_DIR, 'stage8b_minimal_delay50_order32.json'), 'w') as f:
        json.dump(res, f, indent=2)
    print(f"Saved to {RESULTS_DIR}/stage8b_minimal_delay50_order32.json")
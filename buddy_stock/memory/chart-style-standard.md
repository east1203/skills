---
name: chart-style-standard
description: "Standard matplotlib chart format for all investment analysis charts — dual-axis, phase shading, annotations, footer"
metadata: 
  node_type: memory
  type: project
  originSessionId: 25f303a3-44c0-4358-8e2a-db61c86e7484
---

All charts for investment analysis must follow this standard format:

## Global Settings
```python
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False
```

## Figure Setup
- `figsize=(20, 10)` for dual-axis charts
- `fig.suptitle(fontsize=18, fontweight='bold', y=0.97)`
- `plt.tight_layout(rect=[0, 0.12, 1, 0.93])` to leave room for bottom text

## Dual-Axis Format (stock price vs product price)
- **Left axis (ax1)**: Stock price — `#E53935` color, fill_between with alpha=0.12
- **Right axis (ax2/twinx)**: Product price — `#1565C0` color, square markers `'s-'`, markersize=10, markerfacecolor='white', markeredgewidth=2.5

## Phase Shading (axvspan)
- Use alpha=0.06-0.08 with distinct colors per phase
- Label each phase with white-bordered text box at top of chart
- `bbox=dict(boxstyle='round,pad=0.2', facecolor='white', edgecolor=color, alpha=0.6)`

## Key Annotations
- Mark turning points with colored arrows: `arrowprops=dict(arrowstyle='->', color=color, lw=1.5)`
- Green = bottoms/positive, Red = tops/negative, Orange = warnings, Blue = neutral
- Offset: -45 to -55 for red/orange (above point), +25 to +30 for green (below point)

## Bottom Analysis Box
```python
ax1.text(0.5, -0.17, analysis_text, transform=ax1.transAxes, fontsize=9.5,
        fontfamily='Microsoft YaHei', verticalalignment='top', horizontalalignment='center',
        bbox=dict(boxstyle='round,pad=0.8', facecolor='#FAFAFA', edgecolor='#BDBDBD', alpha=0.95))
```

## Footer
```python
fig.text(0.5, 0.005, '数据来源: ... | 仅供研究参考', ha='center', fontsize=9, color='gray', style='italic')
```

## Grid & Legend
- `ax1.grid(True, alpha=0.25, linestyle='--')`
- Legend: upper left, framealpha=0.9, fontsize=11
- X-axis: `ticker.MultipleLocator(30)` for monthly, rotation=45

## Output
- `plt.savefig(path, dpi=180, bbox_inches='tight', facecolor='white')`
- Save to company directory: `公司资料/{行业}/{公司名}/`

**Why:** Consistent visual language across all analysis charts — makes cross-period comparisons intuitive.
**How to apply:** Use this exact format for any dual-axis price comparison chart going forward.

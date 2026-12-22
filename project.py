import math
import matplotlib.pyplot as plt
from matplotlib.widgets import CheckButtons

# чтобы кнопки не пропадали после отрисовки
widgets = []

def read_parameters(filename):
    data = {}
    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            key, val = line.split('=', 1)
            data[key.strip()] = val.strip()

    L = float(data['profile_length'])
    n_layers = int(data['layers_count'])

    glubina = []
    for x in data['glubina'].split(','):
        glubina.append(float(x))

    velocities = []
    for x in data['velocities'].split(','):
        velocities.append(float(x))

    # считаем мощности слоев из глубин границ
    h = []
    prev_z = 0.0
    for d in glubina:
        h.append(d - prev_z)
        prev_z = d

    return L, n_layers, glubina, h, velocities


def calc_head_waves(n_layers, h, v):
    waves = []

    for m in range(1, n_layers + 1):
        vm = v[m]
        # проверяем, что скорость ниже границы больше всех верхних
        if vm <= max(v[:m]):
            print(f"На границе {m} головная волна не образуется")
            continue

        xn = 0.0
        tn = 0.0
        angles = []

        for i in range(m):
            alpha = math.asin(v[i] / vm)
            angles.append(alpha)
            xn += 2 * h[i] * math.tan(alpha)
            tn += 2 * h[i] / (v[i] * math.cos(alpha))

        waves.append({'m': m,'vm': vm,'xn': xn,'tn': tn,'angles': angles})
    return waves

def add_checkboxes(fig, groups):
    labels = list(groups.keys())
    states = [True] * len(labels)

    ax_check = fig.add_axes([0.73, 0.35, 0.25, 0.35])
    ax_check.set_title('Волны:', fontsize=10, loc='left')
    cb = CheckButtons(ax_check, labels, states)

    def toggle(label):
        for obj in groups[label]:
            obj.set_visible(not obj.get_visible())
        fig.canvas.draw_idle()

    cb.on_clicked(toggle)
    widgets.append(cb)


def plot_hodographs(L, v, waves):
    n_points = 1000
    x_vals = []
    for i in range(n_points + 1):
        x_vals.append(L * i / n_points)
    v0 = v[0]

    fig, ax = plt.subplots(figsize=(11, 6))
    fig.subplots_adjust(right=0.70)
    groups = {}

    # прямая волна
    t_dir = []
    for x in x_vals:
        t_dir.append(x / v0)
    line_dir, = ax.plot(x_vals, t_dir, label=f'Прямая (V0={v0:g} м/с)')
    groups[f'Прямая (V0={v0:g})'] = [line_dir]

    # головные волны
    for w in waves:
        if w['xn'] > L:
            continue

        x_hw = [w['xn']]
        t_hw = [w['tn']]
        for x in x_vals:
            if x > w['xn']:
                x_hw.append(x)
                t_hw.append(w['tn'] + (x - w['xn']) / w['vm'])
        line_hw, = ax.plot(x_hw, t_hw, label=f"Головная {w['m']} (V{w['m']}={w['vm']:g} м/с)")
        pt = ax.scatter([w['xn']], [w['tn']], color='red', zorder=5, label='Точки головления' if w == waves[0] else None)
        groups[f"Головная {w['m']} (V{w['m']}={w['vm']:g})"] = [line_hw, pt]

    # первые вступления
    t_first = []
    for x in x_vals:
        times = [x / v0]
        for w in waves:
            if x >= w['xn']:
                times.append(w['tn'] + (x - w['xn']) / w['vm'])
        t_first.append(min(times))

    line_first, = ax.plot(x_vals, t_first, 'k--', linewidth=2.5, label='Первые вступления')
    groups['Первые вступления'] = [line_first]

    ax.set_title('Годографы волн и первых вступлений')
    ax.set_xlabel('Расстояние X, м')
    ax.set_ylabel('Время t, с')
    ax.set_xlim(0, L)
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.5)
    ax.legend(loc='upper left')

    add_checkboxes(fig, groups)


def plot_rays(L, glubina, h, waves):
    fig, ax = plt.subplots(figsize=(11, 5.5))
    fig.subplots_adjust(right=0.70)

    ax.plot([0, L], [0, 0], 'k-', linewidth=2, label='Поверхность')
    for i, d in enumerate(glubina):
        ax.plot([0, L], [-d, -d], color='orange', label='Границы' if i == 0 else None)

    colors = ['red', 'green', 'blue']
    groups = {}

    for idx, w in enumerate(waves):
        m = w['m']
        c = colors[idx % len(colors)]
        items = []

        dx = []
        for i in range(m):
            dx.append(h[i] * math.tan(w['angles'][i]))

        # луч вниз до границы m
        x_down, z_down = [0.0], [0.0]
        for i in range(m):
            x_down.append(x_down[-1] + dx[i])
            z_down.append(-glubina[i])

        # луч вверх в точку головления
        x_up, z_up = [x_down[-1]], [z_down[-1]]
        for i in reversed(range(m)):
            x_up.append(x_up[-1] + dx[i])
            z_up.append(0.0 if i == 0 else -glubina[i - 1])

        r1, = ax.plot(x_down + x_up[1:], z_down + z_up[1:], color=c, label=f'Граница {m}')
        dot = ax.scatter([w['xn']], [0], color=c, zorder=5)
        txt = ax.text(w['xn'], 2, f'N{m}', color=c, ha='center')
        items.extend([r1, dot, txt])

        # луч в приемник на конце профиля
        if w['xn'] < L:
            x_lift = L - x_down[-1]
            x_up2, z_up2 = [x_lift], [-glubina[m - 1]]
            for i in reversed(range(m)):
                x_up2.append(x_up2[-1] + dx[i])
                z_up2.append(0.0 if i == 0 else -glubina[i - 1])

            r2, = ax.plot(x_down + [x_lift] + x_up2[1:], z_down + [-glubina[m - 1]] + z_up2[1:], color=c)
            items.append(r2)

        groups[f'Граница {m}'] = items

    ax.set_title('Лучевая схема головных волн')
    ax.set_xlabel('X, м')
    ax.set_ylabel('Z, м')
    ax.set_xlim(0, L)
    ax.set_ylim(-glubina[-1] * 1.15, glubina[-1] * 0.12)
    ax.grid(True, alpha=0.5)
    ax.legend(loc='lower left')

    if groups:
        add_checkboxes(fig, groups)


L, n_layers, glubina, h, v = read_parameters('parameters.txt')
waves = calc_head_waves(n_layers, h, v)

for w in waves:
    deg = math.degrees(w['angles'][0])
    print("Граница", w['m'], ": X_N =", round(w['xn'], 2), "м, t_N =", round(w['tn'], 5), "с, угол =", round(deg, 2))

plot_hodographs(L, v, waves)
plot_rays(L, glubina, h, waves)
plt.show()

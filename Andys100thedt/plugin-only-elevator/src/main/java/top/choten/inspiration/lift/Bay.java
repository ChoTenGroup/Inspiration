package top.choten.inspiration.lift;

/** Positions are feet elevations. x,z refer to the central block, not its corner. */
enum Bay {
    A(-15, 5.0, "封闭货梯", "转移"),
    B(-5, 4.5, "导轨吊笼", "乘坐"),
    C(5, 4.5, "步进平台", "半砖"),
    D(15, 4.5, "悬浮平台", "重力"),
    E(25, 4.5, "液压升降台", "碰撞");

    static final int BASE = 64;
    final int x;
    final double rise;
    final String title, method;

    Bay(int x, double rise, String title, String method) {
        this.x = x;
        this.rise = rise;
        this.title = title;
        this.method = method;
    }

    double center() { return x + .5; }
    double feet(int level) { return BASE + level * rise; }
    int threshold(int level) { return (int) Math.ceil(feet(level)); }
    boolean inside(double px, double pz) {
        return px > x - 1 && px < x + 2 && pz > -1 && pz < 2;
    }

    static Bay parse(String name) {
        for (Bay bay : values()) if (bay.name().equalsIgnoreCase(name)) return bay;
        return null;
    }
}

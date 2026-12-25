public class JavaDispatch {
    /** Send the nearest driver to every order. Return the total distance in city blocks. */
    static long nearestDrivers(int orders, int drivers) {
        // Made-up but repeatable positions on a 10,000 x 10,000 block city.
        long[] driverX = new long[drivers];
        long[] driverY = new long[drivers];
        for (int i = 0; i < drivers; i++) {
            driverX[i] = i * 7919L % 10_000;
            driverY[i] = i * 6101L % 10_000;
        }
        long total = 0;
        for (int i = 0; i < orders; i++) {
            long x = i * 3571L % 10_000, y = i * 9241L % 10_000;
            total += nearest(x, y, driverX, driverY);
        }
        return total;
    }

    /** The distance to the nearest driver. A separate method, so that the JVM can compile it fully. */
    static long nearest(long x, long y, long[] driverX, long[] driverY) {
        long nearest = 20_000;
        for (int d = 0; d < driverX.length; d++) {
            long distance = Math.abs(x - driverX[d]) + Math.abs(y - driverY[d]);
            if (distance < nearest) {
                nearest = distance;
            }
        }
        return nearest;
    }

    public static void main(String[] args) {
        long started = System.nanoTime();
        long total = nearestDrivers(Integer.parseInt(args[0]), Integer.parseInt(args[1]));
        System.out.println(total + " " + (System.nanoTime() - started) / 1e9);
    }
}

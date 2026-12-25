use pyo3::prelude::*;

/// Send the nearest driver to every order. Return the total distance in city blocks.
#[pyfunction]
pub fn nearest_drivers(py: Python<'_>, orders: i64, drivers: i64) -> i64 {
    // detach() releases the GIL, so other Python threads keep running meanwhile.
    py.detach(|| total_distance(orders, drivers))
}

fn total_distance(orders: i64, drivers: i64) -> i64 {
    // Made-up but repeatable positions on a 10,000 x 10,000 block city.
    let driver_positions: Vec<(i64, i64)> = (0..drivers)
        .map(|i| (i * 7919 % 10_000, i * 6101 % 10_000))
        .collect();
    let mut total = 0;
    for i in 0..orders {
        let (x, y) = (i * 3571 % 10_000, i * 9241 % 10_000);
        let mut nearest = 20_000;
        for (driver_x, driver_y) in &driver_positions {
            let distance = (x - driver_x).abs() + (y - driver_y).abs();
            if distance < nearest {
                nearest = distance;
            }
        }
        total += nearest;
    }
    total
}

#[cfg(test)]
mod tests {
    use super::total_distance;

    #[test]
    fn picks_the_nearest_driver() {
        // Order 0 is at (0, 0), right where driver 0 is.
        // Order 1 is at (3571, 9241). Driver 1, at (7919, 6101), is the nearest.
        assert_eq!(total_distance(2, 2), (7919 - 3571) + (9241 - 6101));
    }

    #[test]
    fn no_orders_means_no_distance() {
        assert_eq!(total_distance(0, 5), 0);
    }
}

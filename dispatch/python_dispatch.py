def nearest_drivers(orders, drivers):
    """Send the nearest driver to every order. Return the total distance in city blocks."""
    # Made-up but repeatable positions on a 10,000 x 10,000 block city.
    driver_positions = [(i * 7919 % 10_000, i * 6101 % 10_000) for i in range(drivers)]
    total = 0
    for i in range(orders):
        x, y = i * 3571 % 10_000, i * 9241 % 10_000
        nearest = 20_000
        for driver_x, driver_y in driver_positions:
            distance = abs(x - driver_x) + abs(y - driver_y)
            if distance < nearest:
                nearest = distance
        total += nearest
    return total

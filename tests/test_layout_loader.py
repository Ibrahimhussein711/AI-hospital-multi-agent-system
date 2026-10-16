from medical_rag.layout_loader import order_page_blocks


def make_block(x0, y0, x1, y1, text):
    return (x0, y0, x1, y1, text, 0, 0)


def test_two_column_reading_order():
    left_top = make_block(
        49, 60, 286, 100,
        "Left column first medical paragraph with clinical information"
    )
    left_bottom = make_block(
        49, 150, 286, 210,
        "Left column second medical paragraph with clinical information"
    )
    right_top = make_block(
        302, 60, 538, 100,
        "Right column first medical paragraph with clinical information"
    )
    right_bottom = make_block(
        302, 150, 538, 210,
        "Right column second medical paragraph with clinical information"
    )

    blocks = [
        right_bottom,
        left_bottom,
        right_top,
        left_top,
    ]

    ordered, layout = order_page_blocks(
        blocks, page_width=585
    )

    assert layout == "two_column"
    assert ordered == [
        left_top,
        left_bottom,
        right_top,
        right_bottom,
    ]


def test_preserve_full_width_heading():
    heading = make_block(
        49, 10, 538, 40,
        "Clinical practice guideline full width heading"
    )

    blocks = [
        make_block(
            49, 60, 286, 100,
            "Medical paragraph in the left column with important information"
        ),
        make_block(
            49, 120, 286, 160,
            "Additional clinical content within the left document column"
        ),
        make_block(
            302, 60, 538, 100,
            "Medical paragraph in the right column with important information"
        ),
        make_block(
            302, 120, 538, 160,
            "Additional clinical content within the right document column"
        ),
    ]

    ordered, layout = order_page_blocks(
        blocks + [heading],
        page_width=585,
    )

    assert layout == "two_column"
    assert ordered[0] == heading
    assert len(ordered) == 5
    assert set(ordered) == set(blocks + [heading])


def test_single_column_reading_order():
    first = make_block(
        49, 50, 286, 100,
        "The first medical paragraph appears at the top"
    )
    second = make_block(
        49, 150, 286, 200,
        "The second medical paragraph appears below"
    )

    ordered, layout = order_page_blocks(
        [second, first],
        page_width=585,
    )

    assert layout == "single_column"
    assert ordered == [first, second]
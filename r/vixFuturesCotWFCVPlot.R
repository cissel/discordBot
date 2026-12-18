#!/usr/bin/env Rscript
# vixFuturesCotWFCVPlot.R - vix_futures_speculator_positioning WFCV strategy backtest (navy theme)
suppressPackageStartupMessages({ library(ggplot2); library(dplyr); library(readr); library(tidyr); library(patchwork) })
base <- path.expand("~/discordBot/outputs/research/structural")
d <- read_csv(file.path(base, "vix_futures_speculator_positioning_WFCV_daily.csv"), show_col_types = FALSE)
bg <- "#02233F"; txt <- "white"; grid <- "#274066"
thm <- theme_minimal(base_size = 12) +
  theme(plot.background = element_rect(fill = bg, colour = bg), panel.background = element_rect(fill = bg, colour = bg),
        panel.grid.major = element_line(colour = grid, linewidth = 0.3), panel.grid.minor = element_blank(),
        text = element_text(colour = txt), axis.text = element_text(colour = txt),
        plot.title = element_text(colour = txt, face = "bold"), plot.subtitle = element_text(colour = txt),
        plot.caption = element_text(colour = txt), legend.text = element_text(colour = txt),
        legend.title = element_text(colour = txt), legend.background = element_rect(fill = bg, colour = bg),
        legend.key = element_rect(fill = bg, colour = bg))

a <- d |> arrange(date) |>
  transmute(date, `BASELINE (SPY always long, 1.0x)` = cumprod(1 + ret_baseline) - 1,
            `PROPOSED (1.5x tilt on extreme-net-long decile)` = cumprod(1 + ret_proposed) - 1) |>
  pivot_longer(-date, names_to = "series", values_to = "cum")
p1 <- ggplot(a, aes(date, cum, colour = series)) + geom_line(linewidth = 0.9) +
  scale_colour_manual(values = c(`BASELINE (SPY always long, 1.0x)` = "#2E7BE0",
                                 `PROPOSED (1.5x tilt on extreme-net-long decile)` = "#E0A02E")) +
  scale_y_continuous(labels = scales::percent) +
  labs(title = "vix_futures_speculator_positioning: SPY exposure-tilt overlay, cumulative return",
       subtitle = "PROPOSED tilts to 1.5x when walk-forward VIX-futures speculator net-long positioning is in its top decile",
       x = NULL, y = "cumulative return", colour = NULL) + thm

m <- d |> mutate(month = as.Date(cut(date, "month"))) |>
  group_by(month) |>
  summarise(baseline = sum(ret_baseline), proposed = sum(ret_proposed), .groups = "drop") |>
  pivot_longer(-month, names_to = "series", values_to = "ret")
p2 <- ggplot(m, aes(month, ret, fill = series)) + geom_col(position = "dodge") +
  scale_fill_manual(values = c(baseline = "#2E7BE0", proposed = "#E0A02E")) +
  scale_y_continuous(labels = scales::percent) +
  labs(title = "Monthly return, BASELINE vs PROPOSED",
       subtitle = "Does the 1.5x extreme-net-long tilt improve on buy-and-hold without worsening drawdowns?",
       x = NULL, y = "monthly return", fill = NULL) + thm

p <- p1 / p2 & theme(plot.background = element_rect(fill = bg, colour = bg))
ggsave(file.path(base, "vix_futures_speculator_positioning_WFCV.png"), p, width = 13, height = 9, dpi = 150, bg = bg)

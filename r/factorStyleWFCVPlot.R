#!/usr/bin/env Rscript
# factorStyleWFCVPlot.R - factor_style_rotation WFCV backtest (navy theme)
suppressPackageStartupMessages({ library(ggplot2); library(dplyr); library(readr); library(tidyr); library(patchwork) })
base <- path.expand("~/discordBot/outputs/research/structural")
d <- read_csv(file.path(base, "factor_style_rotation_WFCV_daily.csv"), show_col_types = FALSE)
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
  transmute(date, `BASELINE (SPY always long 1.0x)` = cumprod(1 + ret_baseline) - 1,
            `PROPOSED (1.3x in q4 style regime)` = cumprod(1 + ret_proposed) - 1) |>
  pivot_longer(-date, names_to = "series", values_to = "cum")
p1 <- ggplot(a, aes(date, cum, colour = series)) + geom_line(linewidth = 0.9) +
  scale_colour_manual(values = c(`BASELINE (SPY always long 1.0x)` = "#2E7BE0",
                                 `PROPOSED (1.3x in q4 style regime)` = "#E0A02E")) +
  scale_y_continuous(labels = scales::percent) +
  labs(title = "factor_style_rotation: growth/value q4-regime exposure tilt, cumulative return",
       subtitle = "Sharpe DOES improve (0.763->0.799) but worst month gets worse (-9.7% -> -10.4%) -- closest call in the program, still an overall FAIL",
       x = NULL, y = "cumulative return", colour = NULL) + thm

m <- d |> mutate(month = as.Date(cut(date, "month"))) |>
  group_by(month) |>
  summarise(baseline = sum(ret_baseline), proposed = sum(ret_proposed), .groups = "drop") |>
  pivot_longer(-month, names_to = "series", values_to = "ret")
p2 <- ggplot(m, aes(month, ret, fill = series)) + geom_col(position = "dodge") +
  scale_fill_manual(values = c(baseline = "#2E7BE0", proposed = "#E0A02E")) +
  scale_y_continuous(labels = scales::percent) +
  labs(title = "Monthly return, BASELINE vs PROPOSED",
       x = NULL, y = "monthly return", fill = NULL) + thm

p <- p1 / p2 & theme(plot.background = element_rect(fill = bg, colour = bg))
ggsave(file.path(base, "factor_style_rotation_WFCV.png"), p, width = 13, height = 9, dpi = 150, bg = bg)

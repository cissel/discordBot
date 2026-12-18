#!/usr/bin/env Rscript
# magnetGateTradesPlot.R - navy-theme plot of the TRADE-LEVEL block-magnet gate.
suppressPackageStartupMessages({library(ggplot2); library(dplyr); library(tidyr)})
BG <- "#02233F"; TXT <- "white"; GRID <- "#274066"
d <- read.csv("~/discordBot/outputs/research/magnet/gate_trades_plot_data.csv")
d <- d %>% filter(value %in% c("single","SPY")) %>%
  mutate(cohort = sub("\\|universe", "", split),
         horizon = factor(horizon, levels = c("10s","30s","60s","2m","5m","15m","30m","60m")),
         value = factor(value, levels = c("single","SPY"), labels = c("Single names (10 tickers, May-Oct 2026)","SPY (2022-2026)")),
         direction = factor(direction, levels = c("above","below"), labels = c("Print ABOVE market","Print BELOW market")))
long <- bind_rows(
  d %>% filter(cohort == "primary_no_pre60") %>% transmute(value, direction, horizon, series = "Fresh print (level NOT traded in prior 60s)", rate = touch),
  d %>% filter(cohort == "primary_no_pre60") %>% transmute(value, direction, horizon, series = "Placebo (same day, same distance, 5-30 min earlier)", rate = placebo),
  d %>% filter(cohort == "all") %>% transmute(value, direction, horizon, series = "All prints incl. late-reported (level already traded)", rate = touch))
lab <- d %>% filter(cohort == "primary_no_pre60") %>% mutate(lab = sprintf("%+.1f", excess * 100), y = pmax(touch, placebo) + 0.06)
p <- ggplot(long, aes(horizon, rate, colour = series, group = series)) +
  geom_line(linewidth = 1) + geom_point(size = 2.2) +
  geom_text(data = lab, aes(horizon, y, label = lab), inherit.aes = FALSE, colour = TXT, size = 3) +
  facet_grid(direction ~ value) +
  scale_colour_manual(values = c("#E0A02E", "#2E7BE0", "#7B4CE0")) +
  scale_y_continuous(labels = scales::percent, limits = c(0, 1)) +
  labs(title = "Block-print magnet, trade level: P(price trades at the print level within h) vs placebo",
       subtitle = "Labels = fresh-print minus placebo, points. Gold vs blue is the test. Purple shows the late-report artifact: 56% of prints stamped after the level had already traded.",
       x = "Horizon after print", y = "Touch probability", colour = NULL,
       caption = "ref = last eligible trade before the stamp. 30m/60m control = other-day vol-matched 1-min control. Prints 09:31-15:55 ET.") +
  theme_minimal(base_size = 12) +
  theme(plot.background = element_rect(fill = BG, colour = BG), panel.background = element_rect(fill = BG, colour = BG),
        panel.grid.major = element_line(colour = GRID), panel.grid.minor = element_blank(),
        text = element_text(colour = TXT), axis.text = element_text(colour = TXT),
        strip.text = element_text(colour = TXT, face = "bold"), plot.caption = element_text(colour = TXT),
        legend.position = "bottom", legend.text = element_text(colour = TXT), legend.direction = "vertical")
ggsave("~/discordBot/outputs/research/magnet/gate_trades_plot.png", p, width = 13, height = 8, dpi = 150, bg = BG)
cat("saved\n")

#!/usr/bin/env Rscript
# magnetGatePlot.R - navy-theme plot of the intraday block-magnet gate.
# Touch rate vs vol-matched control by horizon, above/below, pooled/SPY/single.
suppressPackageStartupMessages({library(ggplot2); library(dplyr); library(tidyr)})
BG <- "#02233F"; TXT <- "white"; GRID <- "#274066"
d <- read.csv("~/discordBot/outputs/research/magnet/gate_plot_data.csv")
d$horizon <- factor(d$horizon, levels = c("5m","15m","30m","60m","120m","close"))
d$value <- factor(d$value, levels = c("pooled","SPY","single"),
                  labels = c("Pooled (all prints)","SPY only","Single names only"))
long <- d %>% select(value, direction, horizon, n, touch, ctl_vm) %>%
  pivot_longer(c(touch, ctl_vm), names_to = "series", values_to = "rate") %>%
  mutate(series = recode(series, touch = "After block print", ctl_vm = "Vol-matched control (same ticker/minute/distance)"))
ci <- d %>% mutate(lab = sprintf("%+.1f", excess_vm * 100))
p <- ggplot(long, aes(horizon, rate, colour = series, group = series)) +
  geom_line(linewidth = 1) + geom_point(size = 2.4) +
  geom_text(data = ci, aes(horizon, pmax(touch, ctl_vm) + 0.04, label = lab),
            inherit.aes = FALSE, colour = TXT, size = 3) +
  facet_grid(direction ~ value, labeller = labeller(direction = c(above = "Print ABOVE market", below = "Print BELOW market"))) +
  scale_colour_manual(values = c("#E0A02E", "#2E7BE0")) +
  scale_y_continuous(labels = scales::percent, limits = c(0, 1.05)) +
  labs(title = "Does price get pulled to the block print level? Intraday touch rate vs matched control",
       subtitle = "Label = excess in points (print minus vol-matched control). Prints 09:35-15:30 ET, print bar excluded.",
       x = "Horizon after print", y = "P(level touched within horizon)", colour = NULL,
       caption = "Control: same ticker, same minute of day, every other day in the same realised-vol tercile, same signed distance.") +
  theme_minimal(base_size = 12) +
  theme(plot.background = element_rect(fill = BG, colour = BG), panel.background = element_rect(fill = BG, colour = BG),
        panel.grid.major = element_line(colour = GRID), panel.grid.minor = element_blank(),
        text = element_text(colour = TXT), axis.text = element_text(colour = TXT),
        strip.text = element_text(colour = TXT, face = "bold"), plot.caption = element_text(colour = TXT),
        legend.position = "bottom", legend.text = element_text(colour = TXT))
ggsave("~/discordBot/outputs/research/magnet/gate_plot.png", p, width = 13, height = 7.5, dpi = 150, bg = BG)
cat("saved gate_plot.png\n")

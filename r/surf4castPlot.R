# surf4castPlot.R by JHCV
#
# Rewritten 2026-10-23: surfguru.com redesigned their page and the old
# rvest scrape (div.surf-hgt / .forecast-time / .wnd-spd / .wnd-dir) no
# longer matches anything, so this now pulls swell from the Open-Meteo
# Marine API and wind from the Open-Meteo Forecast API instead of
# scraping an HTML page. Both are free, keyed, stable JSON APIs with no
# page-layout dependency, so a future site redesign can't break this again.

##### Required Packages #####

library(tidyverse)
library(httr)
library(jsonlite)
library(magick)

#####

##### Plot Appearance Theme #####

myTheme <- theme(legend.position = "none",
                 plot.background = element_rect(fill = "#02233F"),
                 panel.background = element_rect(fill = "#02233F"),
                 panel.grid = element_line(color = "#274066"),
                 axis.ticks = element_line(color = "#274066"),
                 axis.text = element_text(color = "white"),
                 axis.title = element_text(color = "white"),
                 plot.title = element_text(color = "white",
                                           hjust = .5),
                 plot.subtitle = element_text(color = "white",
                                              hjust = .5),
                 plot.caption = element_text(color = "white"),
                 strip.background = element_rect(fill = "#02233F"),
                 strip.text = element_text(color = "white"))

#####

# Windows file path
#setwd("C:/Users/james/projects/discordBot")

# Mac file path
setwd("~/discordBot")

##### Config #####

PIER_LAT <- 30.2960
PIER_LON <- -81.3870
FORECAST_DAYS <- 4   # today + 3 days ahead
STEP_HOURS <- 3      # one bar every 3 hours

#####

##### Helpers #####

# 16-point compass direction from a bearing in degrees
degToCompass <- function(deg) {

  dirs <- c("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")

  idx <- (floor(((deg %% 360) / 22.5) + 0.5) %% 16) + 1

  return(dirs[idx])

}

# GET + parse an Open-Meteo JSON endpoint, with a clear error on failure
fetchOpenMeteo <- function(url, label) {

  resp <- tryCatch(
    GET(url, timeout(20)),
    error = function(e) stop(paste0("Request failed for ", label, ": ", conditionMessage(e)))
  )

  if (http_error(resp)) {

    stop(paste0(label, " returned HTTP ", status_code(resp), ": ",
               content(resp, "text", encoding = "UTF-8")))

  }

  parsed <- fromJSON(content(resp, "text", encoding = "UTF-8"))

  if (is.null(parsed$hourly)) {

    stop(paste0(label, " response had no 'hourly' block -- API contract may have changed"))

  }

  return(parsed$hourly)

}

#####

##### Surf Forecast Dataframe #####

surfFcstDf <- function() {

  marineUrl <- paste0(
    "https://marine-api.open-meteo.com/v1/marine",
    "?latitude=", PIER_LAT,
    "&longitude=", PIER_LON,
    "&hourly=swell_wave_height,swell_wave_period,swell_wave_direction",
    "&timezone=America%2FNew_York",
    "&forecast_days=", FORECAST_DAYS,
    "&length_unit=imperial"
  )

  windUrl <- paste0(
    "https://api.open-meteo.com/v1/forecast",
    "?latitude=", PIER_LAT,
    "&longitude=", PIER_LON,
    "&hourly=wind_speed_10m,wind_direction_10m",
    "&wind_speed_unit=mph",
    "&timezone=America%2FNew_York",
    "&forecast_days=", FORECAST_DAYS
  )

  marine <- fetchOpenMeteo(marineUrl, "Open-Meteo Marine API")
  wind <- fetchOpenMeteo(windUrl, "Open-Meteo Forecast API")

  if (length(marine$time) == 0 || length(wind$time) == 0) {

    stop("Open-Meteo returned an empty forecast series")

  }

  fcstDF <- data.frame(
    datetime = as.POSIXct(marine$time, format = "%Y-%m-%dT%H:%M", tz = "America/New_York"),
    swellHt = as.numeric(marine$swell_wave_height),
    swellPrd = as.numeric(marine$swell_wave_period),
    swellDirDeg = as.numeric(marine$swell_wave_direction)
  )

  windDF <- data.frame(
    datetime = as.POSIXct(wind$time, format = "%Y-%m-%dT%H:%M", tz = "America/New_York"),
    windSpd = as.numeric(wind$wind_speed_10m),
    windDirDeg = as.numeric(wind$wind_direction_10m)
  )

  fcstDF <- inner_join(fcstDF, windDF, by = "datetime")

  if (nrow(fcstDF) == 0) {

    stop("Marine and wind forecast timestamps didn't line up -- no joined rows")

  }

  # keep one bar every STEP_HOURS to avoid an overcrowded plot
  fcstDF <- fcstDF[as.numeric(format(fcstDF$datetime, "%H")) %% STEP_HOURS == 0, ]

  fcstDF$date <- as.Date(fcstDF$datetime)
  fcstDF$time <- tolower(format(fcstDF$datetime, "%I%p"))
  fcstDF$time <- sub("^0", "", fcstDF$time)
  fcstDF$timef <- factor(fcstDF$time, levels = unique(fcstDF$time))

  fcstDF$swellDir <- sapply(fcstDF$swellDirDeg, degToCompass)
  fcstDF$windDir <- sapply(fcstDF$windDirDeg, degToCompass)

  fcstDF <- fcstDF |>

    select(date,
           time,
           timef,
           datetime,
           swellHt,
           swellPrd,
           swellDir,
           windSpd,
           windDir)

  return(fcstDF)

}

#####

##### Surf Forecast Plot #####

plotSurfFcst <- function() {

  sfdf <- surfFcstDf()

  sfp <- ggplot(sfdf,
                aes(x = timef)) +

    geom_bar(aes(weight = swellHt),
             fill = "white") +

    geom_text(aes(y = swellHt+.3,
                  label = paste(round(swellHt, 1),
                                "ft",
                                sep = "")),
              color = "white",
              size = 2) +

    geom_text(aes(y = swellHt-.3,
                  label = paste(round(swellPrd),
                                "s",
                                sep = "")),
              color = "#02233F",
              size = 2) +

    geom_text(aes(y = .55,
                  label = paste(round(windSpd),
                                "mph",
                                sep = "")),
              color = "#02233F",
              size = 2) +

    geom_text(aes(y = .2,
                  label = windDir),
              color = "#02233F",
              size = 2) +

    facet_wrap(~ date, nrow = 1, scales = "free_x") +

    labs(x = "Time",
         y = "Swell Height (ft)",
         caption = "Source: Open-Meteo Marine + Forecast APIs | JHCV",
         subtitle = Sys.Date(),
         title = "Jax Beach Surf Forecast") +

    myTheme +
    theme(axis.text.x = element_text(size = 6,
                                     angle = -45),
          panel.grid.major.x = element_blank(),
          axis.ticks.x = element_blank())

  print("Generating surf forecast plot...")

  print("Creating outputs/ directory if missing...")

  if (!dir.exists("outputs/weather")) {

    dir.create("outputs/weather")

  }

print("Saving plot to: outputs/weather/surf_fcst.png")

ggsave("outputs/weather/surf_fcst.png",
       plot = sfp,
       width = 10,
       height = 4,
       dpi = 300,
       bg = "transparent")

print("Plot successfully saved!")

}

#####

plotSurfFcst()
